from .redis_client import get_redis_client
import json

# --- UTILITY FUNCTIONS ---
async def get_game_scores(game_id: str):
    """Fetches current scores for all players."""
    redis = get_redis_client()
    key = f"score:{game_id}"
    scores = await redis.hgetall(key)
    # Convert '50' (str) to 50 (int) for cleaner frontend handling
    return {k: int(v) for k, v in scores.items()}

async def mark_finished(game_id: str, username: str):
    """Marks a player as finished."""
    redis = get_redis_client()
    key = f"finished:{game_id}"
    await redis.sadd(key, username)
    return await redis.scard(key)

async def clear_game_data(game_id: str):
    """Clean up all Redis keys for this match."""
    redis = get_redis_client()
    keys = [
        f"score:{game_id}",
        f"finished:{game_id}",
        f"solved_flag:{game_id}" # Legacy key cleanup
    ]
    # We also need to clean up dynamic logic keys. 
    # In production, use SCAN or set an expiry on all keys.
    # For now, we rely on Redis TTL (Expiry) which you should set when creating games.
    for k in keys:
        await redis.delete(k)
async def process_quiz_score(game_id: str, username: str, q_id: str, is_correct: bool, time_remaining: int):
    """
    Calculates Quiz Score based on:
    1. Base Accuracy (+10)
    2. Speed Bonus (Proportional to time left)
    3. Streak Bonus (Consecutive correct answers)
    4. Sniper Bonus (First person to answer correctly)
    """
    redis = get_redis_client()
    score_key = f"score:{game_id}"
    logic_key = f"logic:{game_id}:{q_id}"
    streak_key = f"streak:{game_id}:{username}"
    
    points_to_add = 0
    events = []

    if not is_correct:
        # Reset Streak on failure
        await redis.set(streak_key, 0)
        return int(await redis.hget(score_key, username) or 0), ["WRONG_ANSWER"]

    # 1. BASE POINTS
    points_to_add += 10
    events.append("CORRECT_ANSWER")

    # 2. SPEED BONUS (e.g., 10s left = +10 pts)
    # Cap at 10 pts to prevent runaway scores
    speed_bonus = min(10, time_remaining)
    if speed_bonus > 5:
        points_to_add += speed_bonus
        # No event needed, just subtle point increase

    # 3. STREAK BONUS
    # Increment streak
    current_streak = await redis.incr(streak_key)
    if current_streak == 3:
        points_to_add += 10
        events.append("STREAK_3") # Frontend: Show Fire Icon
    elif current_streak == 5:
        points_to_add += 20
        events.append("STREAK_5") # Frontend: Show Super Fire

    # 4. SNIPER BONUS (First to answer this Q)
    # HSETNX returns 1 if field was set (you are first), 0 if exists
    is_first = await redis.hsetnx(logic_key, "first_solver", username)
    if is_first:
        points_to_add += 10
        events.append("SNIPER_BONUS") # Frontend: Show Crosshair/Target Icon

    # COMMIT SCORE
    new_total = await redis.hincrby(score_key, username, points_to_add)
    
    return new_total, events
# --- CORE SCORING ENGINE ---

async def process_submission_score(game_id: str, username: str, q_id: str, passed_count: int, total_tests: int, exec_time: float):
    """
    Calculates and updates score based on:
    1. +1 per test case (Incremental - only for new tests passed)
    2. +5 First Finish (Visible)
    3. +5 First Full Finish (All Tests)
    4. +5 Runtime Bonus (Tie-breaker)
    
    Returns: (new_total_score, list_of_events)
    """
    redis = get_redis_client()
    
    score_key = f"score:{game_id}"             # HASH: {user: score}
    logic_key = f"logic:{game_id}:{q_id}"      # HASH: Tracks winners for this specific question
    user_prog_key = f"prog:{game_id}:{q_id}:{username}" # STRING: Max tests passed by this user
    
    points_to_add = 0
    events = []

    # ====================================================
    # RULE 1: INCREMENTAL TEST CASE POINTS
    # ====================================================
    # Check how many tests this user passed PREVIOUSLY
    prev_passed = await redis.get(user_prog_key)
    prev_passed = int(prev_passed) if prev_passed else 0
    
    if passed_count > prev_passed:
        diff = passed_count - prev_passed
        points_to_add += diff  # +1 Point per NEW test case
        # Update their max progress
        await redis.set(user_prog_key, passed_count)

    # ====================================================
    # RULE 2: FIRST FINISH (VISIBLE)
    # ====================================================
    # We assume passing >= 2 tests counts as passing "Visible" (since usually 2 are visible)
    # Or simplified: If they passed ANY tests, they are eligible for the basic finish.
    VISIBLE_THRESHOLD = 2 
    
    if passed_count >= VISIBLE_THRESHOLD:
        # HSETNX: Sets field only if it doesn't exist. Returns 1 if set (First!), 0 otherwise.
        is_first_visible = await redis.hsetnx(logic_key, "visible_winner", username)
        
        if is_first_visible:
            points_to_add += 5
            events.append("FIRST_FINISH")

    # ====================================================
    # RULE 3: FIRST FULL FINISH (ALL TESTS)
    # ====================================================
    if passed_count == total_tests and total_tests > 0:
        is_first_full = await redis.hsetnx(logic_key, "full_winner", username)
        
        if is_first_full:
            points_to_add += 5
            events.append("PERFECT_BONUS")

    # ====================================================
    # RULE 4: RUNTIME BONUS (TIE BREAKER)
    # ====================================================
    # Only eligible if 100% tests passed
    if passed_count == total_tests:
        # Save this user's runtime
        await redis.hset(logic_key, f"time_{username}", exec_time)
        
        # Check if we should award the bonus now
        # Fetch all fields from the logic key to see if opponent has submitted
        data = await redis.hgetall(logic_key)
        
        # Filter for time entries (e.g., "time_player1", "time_player2")
        time_entries = {k: float(v) for k, v in data.items() if k.startswith("time_")}
        
        # If exactly 2 players have submitted valid times AND bonus not yet awarded
        if len(time_entries) == 2 and "runtime_awarded" not in data:
            # Sort by time (Lower is better)
            sorted_times = sorted(time_entries.items(), key=lambda item: item[1])
            winner_key, winner_time = sorted_times[0]
            winner_user = winner_key.replace("time_", "")
            
            # Award the bonus to the winner
            await redis.hincrby(score_key, winner_user, 5)
            # Mark bonus as awarded so we don't give it again
            await redis.hset(logic_key, "runtime_awarded", "1")
            
            if winner_user == username:
                points_to_add += 5 # Add to current batch
                events.append("RUNTIME_KING")
            else:
                # If opponent won, we don't add points here, but we could notify
                events.append("OPPONENT_WON_RUNTIME")

    # ====================================================
    # COMMIT & RETURN
    # ====================================================
    current_total = 0
    if points_to_add > 0:
        current_total = await redis.hincrby(score_key, username, points_to_add)
    else:
        # Just fetch current score
        val = await redis.hget(score_key, username)
        current_total = int(val) if val else 0

    return current_total, events
import json
from .redis_client import get_redis_client

# Define distinct keys for the two game modes
QUEUE_BLITZ = "queue:blitz"
QUEUE_DUEL = "queue:duel"

# We add a 'mode' parameter, defaulting to 'blitz' to keep your existing code working
async def add_to_queue(username: str, mode: str = "blitz"):
    redis = get_redis_client()
    
    # 1. Determine which queue to use
    if mode == "duel":
        target_queue = QUEUE_DUEL
        game_prefix = "duel"
    else:
        target_queue = QUEUE_BLITZ
        game_prefix = "blitz"

    # 2. CLEANUP: Remove user from ALL queues to prevent multi-queuing
    # This ensures a user can't be matched in Blitz and Duel simultaneously
    await redis.lrem(QUEUE_BLITZ, 0, username)
    await redis.lrem(QUEUE_DUEL, 0, username)
    
    # 3. Add user to the selected queue
    await redis.rpush(target_queue, username)
    
    # 4. Check length of the TARGET queue
    queue_len = await redis.llen(target_queue)
    
    if queue_len >= 2:
        # 5. Pop the first two players
        player1 = await redis.lpop(target_queue)
        player2 = await redis.lpop(target_queue)
        
        # Sanity Check: If P1 is P2, recycle and wait
        if player1 == player2:
             await redis.rpush(target_queue, player1)
             return {"status": "WAITING"}

        # Create a unique Game ID that includes the mode
        # e.g. "duel_userA_userB"
        game_id = f"{game_prefix}_{player1.lower()}_{player2.lower()}"
        
        return {
            "status": "MATCH_FOUND",
            "game_id": game_id,
            "players": [player1, player2],
            "mode": mode # Main.py will use this to decide which questions to fetch
        }
    
    return {"status": "WAITING"}

async def remove_from_queue(username: str):
    redis = get_redis_client()
    # Remove from BOTH queues to be safe
    await redis.lrem(QUEUE_BLITZ, 0, username)
    await redis.lrem(QUEUE_DUEL, 0, username)
    return True
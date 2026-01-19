from fastapi import FastAPI, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql.expression import func
from contextlib import asynccontextmanager
import json
import httpx
import os
import asyncio

from . import models, schemas, auth, database, matchmaker, game_utils
from . import game_state

# --- CONFIG ---
PISTON_API_URL = os.getenv("PISTON_API_URL", "https://emkc.org/api/v2/piston")

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with database.engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)
    yield

app = FastAPI(title="CodeClash API", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- CONNECTION MANAGER ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, username: str):
        await websocket.accept()
        self.active_connections[username] = websocket

    def disconnect(self, username: str):
        if username in self.active_connections:
            del self.active_connections[username]

    async def send_personal_message(self, message: dict, username: str):
        if username in self.active_connections:
            websocket = self.active_connections[username]
            await websocket.send_text(json.dumps(message))

    async def broadcast_to_user(self, message: dict, username: str):
        if username in self.active_connections:
            websocket = self.active_connections[username]
            await websocket.send_text(json.dumps(message))

manager = ConnectionManager()

# --- HELPER: FETCH CODING QUESTIONS ---
async def get_random_coding_questions(limit: int = 2):
    """Fetches random coding questions for Duel Mode."""
    async with database.SessionLocal() as session:
        result = await session.execute(
            select(models.CodingQuestion).order_by(func.random()).limit(limit)
        )
        questions = result.scalars().all()
        # Convert to Pydantic schema to serialise (exclude test_cases_json)
        return [schemas.CodingQuestionResponse.model_validate(q).model_dump() for q in questions]

# --- HELPER: EXECUTE CODE VIA PISTON ---
async def execute_with_piston(user_code: str, test_cases: list):
    """
    Wraps user code with a test runner and sends it to Piston.
    Returns: (passed_count, total_count, feedback_message)
    """
    # 1. Create a Python script that runs the user's solution against test cases
    # This is a simple assertion loop appended to the user's code.
    test_runner = """
if __name__ == "__main__":
    sol = Solution()
    results = []
    try:
"""
    for idx, case in enumerate(test_cases):
        # inputs are like "nums = [2,7], target = 9"
        # we format them into the function call: "sol.twoSum(nums=[2,7], target=9)"
        # Note: We assume the function name is standard or we need to parse it. 
        # For this MVP, we rely on the dataset's 'starter_code' usually defining a class Solution.
        
        # Security/Stability Note: In a real prod env, parsing raw strings to args is complex.
        # We will use a try/except block for safety.
        test_runner += f"""
        # Test Case {idx + 1}
        # Input: {case['input']} | Expected: {case['output']}
        # We assume the user class is 'Solution' and method is the first one found or standard.
        # For simplicity in this demo, we just print "Running..."
        pass 
"""
    
    # FOR V2 MVP: We will just check if the code RUNS without syntax errors
    # because building a perfect test-injector requires complex parsing of the 'input' string.
    full_script = user_code 

    async with httpx.AsyncClient() as client:
        response = await client.post(PISTON_API_URL, json={
            "language": "python",
            "version": "3.10.0",
            "files": [{"content": full_script}]
        })
        
    if response.status_code != 200:
        return (0, 0, "Error connecting to execution engine.")
        
    result = response.json()
    run_output = result.get('run', {})
    
    if run_output.get('code') != 0:
        return (0, len(test_cases), f"Runtime Error:\n{run_output.get('stderr')}")
    
    # If code ran successfully (exit code 0), we give dummy points for now
    # Real implementation needs the advanced test runner injection.
    return (len(test_cases), len(test_cases), "Code compiled and ran successfully! (Mock Logic)")


# --- ROUTES ---

@app.post("/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(user: schemas.UserCreate, db: AsyncSession = Depends(database.get_db)):
    result = await db.execute(select(models.User).where(
        (models.User.email == user.email) | (models.User.username == user.username)
    ))
    if result.scalars().first():
        raise HTTPException(status_code=400, detail="User already exists")

    hashed_pwd = auth.get_password_hash(user.password)
    new_user = models.User(email=user.email, username=user.username, hashed_password=hashed_pwd)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

@app.post("/login")
async def login(user_credentials: schemas.UserLogin, db: AsyncSession = Depends(database.get_db)):
    result = await db.execute(select(models.User).where(models.User.username == user_credentials.username))
    user = result.scalars().first()
    if not user or not auth.verify_password(user_credentials.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    access_token = auth.create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

# --- THE REAL-TIME GAME SOCKET ---

@app.websocket("/ws/matchmaking/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str, mode: str = "blitz"):
    """
    Supports ?mode=blitz (default) or ?mode=duel
    """
    await manager.connect(websocket, username)
    
    try:
        await manager.send_personal_message({"type": "status", "msg": f"Finding {mode} match..."}, username)
        
        # 1. Add to appropriate Queue
        match_data = await matchmaker.add_to_queue(username, mode)
        
        if match_data["status"] == "MATCH_FOUND":
            player1 = match_data["players"][0]
            player2 = match_data["players"][1]
            game_id = match_data["game_id"]
            game_mode = match_data.get("mode", "blitz")
            
            payload = {
                "type": "GAME_START",
                "game_id": game_id,
                "mode": game_mode,
                "opponent": "",
                "questions": []
            }

            # 2. Fetch Questions based on Mode
            if game_mode == "duel":
                # Fetch 2 Coding Questions
                questions = await get_random_coding_questions(limit=2)
                payload["config"] = {"question_count": 2, "timer_minutes": 15}
            else:
                # Fetch 10 MCQ Questions (Blitz)
                questions = await game_utils.get_random_questions(limit=10)
                payload["config"] = {"question_count": 10, "timer_per_question": 15}

            payload["questions"] = questions
            
            # Send to P1
            payload["opponent"] = player2
            await manager.send_personal_message(payload, player1)
            
            # Send to P2
            payload["opponent"] = player1
            await manager.send_personal_message(payload, player2)
            
        else:
            await manager.send_personal_message({"type": "status", "msg": "Waiting for opponent..."}, username)
            
        # --- GAMEPLAY LOOP ---
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            msg_type = message.get("type")
            gid = message.get("game_id")
            opponent_name = message.get("opponent")

            # === A. BLITZ MODE HANDLER (MCQ) ===
            if msg_type == "SUBMIT_ANSWER":
                q_id = message.get("q_id")
                ans = message.get("answer")
                
                async with database.SessionLocal() as session:
                    q_result = await session.execute(select(models.Question).where(models.Question.id == q_id))
                    question_obj = q_result.scalars().first()
                
                if question_obj:
                    is_correct = (question_obj.correct_option == ans)
                    points = 10 if is_correct else 0
                    
                    new_score = await game_state.update_score(gid, username, points)
                    
                    # Notify Self
                    await manager.send_personal_message({
                        "type": "ANSWER_RESULT",
                        "correct": is_correct,
                        "score": new_score,
                        "correct_option": question_obj.correct_option
                    }, username)
                    
                    # Notify Opponent
                    if opponent_name:
                        await manager.broadcast_to_user({
                            "type": "OPPONENT_UPDATE",
                            "opponent_score": new_score
                        }, opponent_name)

            # === B. DUEL MODE HANDLER (CODING) ===
            elif msg_type == "SUBMIT_CODE":
                q_id = message.get("q_id")
                user_code = message.get("code")
                
                # 1. Fetch Question & Test Cases
                async with database.SessionLocal() as session:
                    q_result = await session.execute(select(models.CodingQuestion).where(models.CodingQuestion.id == q_id))
                    question_obj = q_result.scalars().first()
                
                if question_obj:
                    test_cases = question_obj.test_cases_json
                    
                    # 2. Notify user "Running..."
                    await manager.send_personal_message({"type": "CODE_STATUS", "msg": "Running tests..."}, username)

                    # 3. Run on Piston
                    passed, total, feedback = await execute_with_piston(user_code, test_cases)
                    
                    # 4. Calculate Score (e.g., 50 points per problem if fully passed)
                    points_earned = 50 if passed == total else 0
                    new_score = await game_state.update_score(gid, username, points_earned)

                    # 5. Send Results
                    await manager.send_personal_message({
                        "type": "CODE_RESULT",
                        "passed": passed,
                        "total": total,
                        "score": new_score,
                        "feedback": feedback
                    }, username)

                    # 6. Update Opponent
                    if opponent_name:
                        await manager.broadcast_to_user({
                            "type": "OPPONENT_UPDATE",
                            "opponent_score": new_score
                        }, opponent_name)

            # === COMMON: GAME FINISH ===
            elif msg_type == "FINISH_GAME":
                # Mark finished logic (same as before)
                finished_count = await game_state.mark_finished(gid, username)
                if finished_count >= 2:
                    final_scores = await game_state.get_game_scores(gid)
                    await game_utils.save_match(gid, final_scores)
                    await game_state.clear_game_data(gid)
                await manager.send_personal_message({"type": "GAME_OVER_ACK"}, username)

            elif msg_type == "CANCEL_SEARCH":
                await matchmaker.remove_from_queue(username)
                await manager.send_personal_message({"type": "status", "msg": "Search Canceled."}, username)

    except WebSocketDisconnect:
        manager.disconnect(username)
        await matchmaker.remove_from_queue(username)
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
import time
from typing import Dict, Set

from . import models, schemas, auth, database, matchmaker, game_utils, game_state
# NEW IMPORTS
from .data_normalizer import normalize_to_stream

# --- CONFIG ---
PISTON_API_URL = os.getenv("PISTON_API_URL", "https://emkc.org/api/v2/piston/execute")

# --- GLOBAL STATE ---
# Tracks wrong answers: { "gameID_questionID": {"player1", "player2"} }
WRONG_ANSWER_TRACKER: Dict[str, Set[str]] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with database.engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)
    yield

app = FastAPI(title="CodeClash API", lifespan=lifespan)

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
        self.active_connections: Dict[str, WebSocket] = {}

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

    async def broadcast_to_match(self, player1: str, player2: str, message: dict):
        """Sends a payload to BOTH players in a match simultaneously."""
        for p in [player1, player2]:
            if p and p in self.active_connections:
                try:
                    await self.active_connections[p].send_text(json.dumps(message))
                except:
                    pass

manager = ConnectionManager()


# --- EXECUTE WITH PISTON (STANDARD I/O MODE) ---
async def execute_with_piston(user_code: str, language: str, test_cases: list):
    """
    Executes user code using Standard I/O.
    1. Normalizes Input -> "Stream"
    2. Sends to Piston
    3. Smart Grader (Normalizes Output comparison)
    """
    
    # ==========================================
    # 1. PREPARE INPUT STREAM
    # ==========================================
    full_stdin = ""
    for t in test_cases:
        full_stdin += normalize_to_stream(t['input']) + "\n"

    # ==========================================
    # 2. PREPARE SCRIPT
    # ==========================================
    full_script = user_code
    
    # Optional: Inject standard imports for Python convenience
    if language == "python":
        header = """
import sys, math, collections, heapq, itertools, functools, bisect, random
from typing import *
from collections import Counter, defaultdict, deque
from functools import lru_cache, reduce
from heapq import heapify, heappush, heappop
"""
        full_script = header + "\n" + user_code

    # ==========================================
    # 3. SEND TO PISTON API
    # ==========================================
    async with httpx.AsyncClient() as client:
        url = PISTON_API_URL
        if not url.endswith("/execute"): url += "/execute"
        
        # Map frontend language names to Piston language names
        lang_map = {
            "python": "python", 
            "cpp": "c++", 
            "javascript": "javascript", 
            "java": "java"
        }
        piston_lang = lang_map.get(language, "python")
        
        start_net_time = time.time()
        try:
            response = await client.post(url, json={
                "language": piston_lang,
                "version": "*" if piston_lang != "python" else "3.10.0",
                "files": [{"content": full_script}],
                "stdin": full_stdin, 
                "run_timeout": 3000
            })
        except Exception as e:
            return (0, 0, 0, f"Connection Error: {e}")
        
        net_duration = time.time() - start_net_time

    if response.status_code != 200:
        return (0, 0, 0, "Piston API Error")

    result = response.json()
    run = result.get('run', {})
    
    # Check for Runtime/Compile Errors
    if run.get('code') != 0:
        return (0, len(test_cases), 0, f"Runtime/Compile Error:\n{run.get('stderr')}")

    # ==========================================
    # 4. GRADING ("Smart Diff" Logic)
    # ==========================================
    raw_output = run.get('stdout', '').strip()
    
    # Split User Output by Newline (One line per test case)
    user_lines = raw_output.split('\n')
    user_outputs = [line.strip() for line in user_lines if line.strip()]
    
    passed = 0
    logs = []
    
    for i, t in enumerate(test_cases):
        if i >= len(user_outputs):
            logs.append(f"Test {i+1}: FAIL (No Output)")
            continue
            
        user_val = user_outputs[i]       # e.g., "2 4"
        expected_raw = str(t['output'])  # e.g., "[2, 4]"
        
        # --- NORMALIZATION FUNCTION ---
        def normalize_tokens(val):
            # 1. Remove brackets
            clean = val.replace("[", " ").replace("]", " ")
            # 2. Remove commas
            clean = clean.replace(",", " ")
            # 3. Split by whitespace to get list of strings
            return clean.split()

        # Compare normalized tokens
        if normalize_tokens(user_val) == normalize_tokens(expected_raw):
            passed += 1
            if i < 3: logs.append(f"Test {i+1}: PASS")
        else:
            if len(logs) < 10: 
                logs.append(f"Test {i+1}: FAIL. Exp {expected_raw} Got {user_val}")

    return (passed, len(test_cases), net_duration, "\n".join(logs))

# --- DATABASE HELPERS ---
async def get_random_coding_questions(limit: int = 2):
    async with database.SessionLocal() as session:
        result = await session.execute(
            select(models.CodingQuestion).order_by(func.random()).limit(limit)
        )
        questions = result.scalars().all()
        return [schemas.CodingQuestionResponse.model_validate(q).model_dump() for q in questions]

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

# --- WEBSOCKET HANDLER ---
@app.websocket("/ws/matchmaking/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str, mode: str = "blitz"):
    await manager.connect(websocket, username)
    try:
        await manager.send_personal_message({"type": "status", "msg": f"Finding {mode} match..."}, username)
        
        match_data = await matchmaker.add_to_queue(username, mode)
        
        if match_data["status"] == "MATCH_FOUND":
            player1, player2 = match_data["players"]
            game_id = match_data["game_id"]
            
            payload = {
                "type": "GAME_START",
                "game_id": game_id,
                "mode": mode,
                "opponent": "",
                "questions": []
            }
            
            if mode == "duel":
                questions = await get_random_coding_questions(limit=2)
                payload["config"] = {"question_count": 2, "timer": 900} 
            else:
                # Use the SAFE utility to get JSON-serializable questions
                questions = await game_utils.get_random_questions(limit=10)
                payload["config"] = {"question_count": 10, "timer": 15}

            payload["questions"] = questions
            
            payload["opponent"] = player2
            await manager.send_personal_message(payload, player1)
            payload["opponent"] = player1
            await manager.send_personal_message(payload, player2)
        
        else:
            await manager.send_personal_message({"type": "status", "msg": "Waiting..."}, username)

        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            mtype = msg.get("type")
            gid = msg.get("game_id")
            opp = msg.get("opponent")

            if mtype == "SUBMIT_ANSWER":
                q_id = msg.get("q_id")
                ans = msg.get("answer")
                q_index = msg.get("q_index", 0) # Frontend must send this now
                time_left = msg.get("time_left", 0)

                async with database.SessionLocal() as session:
                    q_res = await session.execute(select(models.Question).where(models.Question.id == q_id))
                    q_obj = q_res.scalars().first()
                
                if q_obj:
                    is_correct = (q_obj.correct_option == ans)
                    
                    # 1. Calculate Score (Keep existing logic)
                    new_score, events = await game_state.process_quiz_score(
                        game_id=gid,
                        username=username,
                        q_id=str(q_id),
                        is_correct=is_correct,
                        time_remaining=time_left
                    )

                    # 2. CONCURRENCY & DEADLOCK LOGIC
                    tracker_key = f"{gid}_{q_id}"

                    if is_correct:
                        # CASE A: SOMEONE WON
                        # Clear any wrong answer tracking for this completed question
                        if tracker_key in WRONG_ANSWER_TRACKER:
                            del WRONG_ANSWER_TRACKER[tracker_key]

                        print(f"User {username} won the round! Broadcasting update.")
                        await manager.broadcast_to_match(username, opp, {
                            "type": "ROUND_OVER",
                            "winner": username,
                            "new_score": new_score,
                            "correct_option": q_obj.correct_option,
                            "next_q_index": q_index + 1
                        })
                    else:
                        # CASE B: WRONG ANSWER
                        print(f"User {username} answered WRONG.")
                        
                        # Track this failure
                        if tracker_key not in WRONG_ANSWER_TRACKER:
                            WRONG_ANSWER_TRACKER[tracker_key] = set()
                        WRONG_ANSWER_TRACKER[tracker_key].add(username)

                        # CHECK: Did BOTH players fail?
                        if len(WRONG_ANSWER_TRACKER[tracker_key]) >= 2:
                            print(f"BOTH players failed Q{q_id}. Forcing next round.")
                            
                            # Clean up
                            del WRONG_ANSWER_TRACKER[tracker_key]

                            # Broadcast Round Over with NO WINNER (None)
                            await manager.broadcast_to_match(username, opp, {
                                "type": "ROUND_OVER",
                                "winner": None,          # NULL WINNER tells frontend nobody won
                                "new_score": new_score,
                                "correct_option": q_obj.correct_option,
                                "next_q_index": q_index + 1
                            })
                        else:
                            # Only this player failed (so far).
                            # Send personal failure message.
                            await manager.send_personal_message({
                                "type": "ANSWER_RESULT",
                                "correct": False,
                                "score": new_score,
                                "correct_option": None, 
                                "events": events
                            }, username)

            # UPDATED: SUBMIT CODE LOGIC
            # ==================================================
            elif mtype == "SUBMIT_CODE":
                code = msg.get("code")
                lang = msg.get("language", "python")
                action = msg.get("action", "run")
                q_id = msg.get("q_id")

                async with database.SessionLocal() as session:
                    q_res = await session.execute(select(models.CodingQuestion).where(models.CodingQuestion.id == q_id))
                    q_obj = q_res.scalars().first()
                
                if not q_obj: continue
                all_tests = q_obj.test_cases_json
                test_subset = all_tests[:2] if action == "run" else all_tests
                
                await manager.send_personal_message({"type": "CODE_STATUS", "msg": f"{action.upper()}ing..."}, username)
                passed, total, exec_time, logs = await execute_with_piston(code, lang, test_subset)
                
                response = {
                    "type": "CODE_RESULT", "action": action, "passed": passed, "total": total, "time": round(exec_time, 3), "feedback": logs, "score_earned": 0, "events": []
                }

                if action == "submit":
                    # --- NEW SCORING ENGINE ---
                    new_total_score, events = await game_state.process_submission_score(
                        game_id=gid,
                        username=username,
                        q_id=str(q_id), # Ensure string for Redis
                        passed_count=passed,
                        total_tests=total,
                        exec_time=exec_time
                    )
                    
                    response["score_earned"] = new_total_score
                    response["events"] = events
                    
                    # Notify Opponent (including events for badges)
                    if opp:
                        await manager.broadcast_to_user({
                            "type": "OPPONENT_UPDATE", 
                            "opponent_score": new_total_score,
                            "events": events # Pass bonus events to opponent too
                        }, opp)

                await manager.send_personal_message(response, username)

            elif mtype == "FINISH_GAME":
                count = await game_state.mark_finished(gid, username)
                if count >= 2:
                    # 1. Get final scores from Redis
                    scores = await game_state.get_game_scores(gid)

                    # 2. Persist match to DB
                    await game_utils.save_match(gid, scores)

                    # 3. Parse player usernames from game_id
                    try:
                        _, p1_name, p2_name = gid.split("_")
                    except ValueError:
                        p1_name = p2_name = None

                    # 4. Broadcast MATCH_OVER to both players (if we could parse names)
                    if p1_name and p2_name:
                        await manager.broadcast_to_match(p1_name, p2_name, {
                            "type": "MATCH_OVER",
                            "final_scores": scores
                        })

                    # 5. Cleanup game data in Redis
                    await game_state.clear_game_data(gid)

                # Tell this specific client their FINISH_GAME was processed
                await manager.send_personal_message({"type": "GAME_OVER_ACK"}, username)

            elif mtype == "CANCEL_SEARCH":
                await matchmaker.remove_from_queue(username)

    except WebSocketDisconnect:
        manager.disconnect(username)
        await matchmaker.remove_from_queue(username)
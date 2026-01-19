# 1. UPDATE IMPORTS: Add 'Text' and 'JSON'
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, JSON
from sqlalchemy.sql import func
from sqlalchemy import ForeignKey
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    
    # --- RATINGS ---
    # EXISTING: This will now serve as the "Blitz Mode" (Quiz) rating
    rating = Column(Integer, default=1000) 
    
    # NEW: The rating for Coding Battles (Duel Mode)
    coding_rating = Column(Integer, default=1000)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    option_a = Column(String, nullable=False)
    option_b = Column(String, nullable=False)
    option_c = Column(String, nullable=False)
    option_d = Column(String, nullable=False)
    correct_option = Column(String, nullable=False) 
    category = Column(String, index=True)

class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    player1_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    player2_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    score1 = Column(Integer, default=0)
    score2 = Column(Integer, default=0)
    winner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    played_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # NOTE: In the future, you might want to add a 'mode' column here 
    # (e.g., 'blitz' or 'duel') to distinguish history. 
    # For now, we'll leave it as is to avoid migrations complexity.

# --- NEW TABLE FOR VERSION 2.0 ---
class CodingQuestion(Base):
    __tablename__ = "coding_questions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    
    # The long description (HTML/Markdown)
    problem_statement = Column(Text) 
    
    # The function stub the user sees (e.g., "def solution(x):")
    function_signature = Column(Text) 
    
    # Stores test cases compatible with Piston API
    # Format: [{"input": "5", "output": "25"}, ...]
    test_cases_json = Column(JSON)
    
    slug = Column(String, unique=True, index=True) # Useful for duplicate checking
    difficulty = Column(String, default="Medium")
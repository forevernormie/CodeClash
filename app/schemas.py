from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List, Any

# --- SHARED PROPERTIES ---
class UserBase(BaseModel):
    username: str
    email: EmailStr

# --- AUTH SCHEMAS ---
class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

# --- RESPONSE SCHEMAS ---
class UserResponse(UserBase):
    id: int
    rating: int          # Blitz Mode Rating
    coding_rating: int   # Duel Mode Rating
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True

# --- BLITZ MODE (QUIZ) ---
class QuestionResponse(BaseModel):
    id: int
    title: str          # This is your Question Text
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str
    category: Optional[str] = None # Optional to prevent validation errors

    class Config:
        from_attributes = True

# --- DUEL MODE (CODING) ---
class CodingQuestionResponse(BaseModel):
    id: int
    title: str
    problem_statement: str  # HTML/Text description
    function_signature: str # The starter code (def solution...)
    difficulty: str
    slug: str
    
    # Note: We intentionally exclude 'test_cases_json' here.
    # The client should NOT know the hidden test cases.

    class Config:
        from_attributes = True

# --- UPDATED SUBMISSION SCHEMA ---
class CodeSubmission(BaseModel):
    game_id: str
    code: str         # The code written by the user
    language: str = "python" # python, cpp, javascript, java
    action: str = "run"      # "run" (Test 2 cases) or "submit" (Test all + Score)
    q_id: int                # We need this to look up test cases

class SubmissionResult(BaseModel):
    passed: int       # Number of tests passed
    total: int        # Total tests run
    score_update: int # Points earned (0 if action is 'run')
    execution_time: float
    message: str      # Detailed logs/feedback
    is_correct: bool  # True if ALL tests passed
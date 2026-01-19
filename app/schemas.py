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
    coding_rating: int   # Duel Mode Rating (NEW)
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True

# --- BLITZ MODE (QUIZ) ---
class QuestionResponse(BaseModel):
    id: int
    title: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    category: str

    class Config:
        from_attributes = True

# --- DUEL MODE (CODING) ---
# This is what the Frontend receives to display the problem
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

# This is what the Frontend sends when a user clicks "Submit Code"
class CodeSubmission(BaseModel):
    game_id: str
    code: str         # The Python code written by the user
    language: str = "python"

# This is the result we send back after running code on Piston
class SubmissionResult(BaseModel):
    passed: bool
    score_update: int
    message: str       # e.g., "Test Case 1 Passed" or "Syntax Error..."
    execution_time: float
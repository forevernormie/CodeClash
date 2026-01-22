from sqlalchemy import select, func
from . import models, database, schemas # <--- Added schemas import

async def get_random_questions(limit: int = 10):
    """Fetches random questions and returns them in the correct Pydantic format."""
    async with database.SessionLocal() as session:
        result = await session.execute(
            select(models.Question).order_by(func.random()).limit(limit)
        )
        questions = result.scalars().all()
        
        # FIX: Use Pydantic to format the data.
        # This ensures 'title', 'option_a', etc. are sent exactly as the frontend expects.
        return [schemas.QuestionResponse.model_validate(q).model_dump() for q in questions]

async def check_answer(question_id: int, user_answer: str) -> bool:
    """Verifies if the submitted answer is correct."""
    async with database.SessionLocal() as session:
        result = await session.execute(
            select(models.Question).where(models.Question.id == question_id)
        )
        question = result.scalars().first()
        
        if not question:
            return False
            
        return question.correct_option.strip().upper() == user_answer.strip().upper()

async def save_match(game_id: str, scores: dict):
    """
    scores dict looks like: {'Manas': '50', 'Devansh': '40'}
    """
    try:
        _, p1_name, p2_name = game_id.split("_")
    except ValueError:
        print(f"Error parsing game_id: {game_id}")
        return

    async with database.SessionLocal() as session:
        # Find User IDs
        result = await session.execute(
            select(models.User).where(models.User.username.in_([p1_name, p2_name]))
        )
        users = result.scalars().all()
        user_map = {u.username: u for u in users}
        
        if len(user_map) < 2:
            print("Error: Could not find players in DB")
            return

        p1_obj = user_map[p1_name]
        p2_obj = user_map[p2_name]
        
        s1 = int(scores.get(p1_name, 0))
        s2 = int(scores.get(p2_name, 0))
        
        winner_id = None
        if s1 > s2:
            winner_id = p1_obj.id
        elif s2 > s1:
            winner_id = p2_obj.id
            
        match = models.Match(
            player1_id=p1_obj.id,
            player2_id=p2_obj.id,
            score1=s1,
            score2=s2,
            winner_id=winner_id
        )
        session.add(match)
        await session.commit()
        print(f"Match Saved: {p1_name} ({s1}) vs {p2_name} ({s2})")
import asyncio
from sqlalchemy import text
from app.database import engine

async def add_missing_columns():
    print("🔧 Fixing Database Schema...")
    
    async with engine.begin() as conn:
        try:
            # 1. Add 'coding_rating' to 'users' table
            # We use IF NOT EXISTS logic via a check or just try/except blocks in SQL
            print("   -> Adding 'coding_rating' column to 'users'...")
            await conn.execute(text("""
                ALTER TABLE users 
                ADD COLUMN IF NOT EXISTS coding_rating INTEGER DEFAULT 1200;
            """))
            
            # 2. Add 'test_cases_json' to 'coding_questions' (Just in case)
            # (Note: coding_questions likely doesn't exist yet, but if it does and is old...)
            # Since create_all handles new tables, we usually don't need this if the table is new.
            
            print("✅ Database patched successfully!")
            
        except Exception as e:
            print(f"❌ Error patching database: {e}")

if __name__ == "__main__":
    asyncio.run(add_missing_columns())
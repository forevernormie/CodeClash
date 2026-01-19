import asyncio
from datasets import load_dataset
from app.database import SessionLocal, engine, Base
from app.models import CodingQuestion
from sqlalchemy import select

async def seed_coding_questions():
    print("🚀 [CODING] Connecting to Hugging Face Hub (newfacade/LeetCodeDataset)...")
    
    # 1. LOAD DATASET
    # Using 'train' split to get ~2.6k questions
    try:
        dataset = load_dataset("newfacade/LeetCodeDataset", split="train")
    except Exception as e:
        print(f"⚠️ Could not load dataset: {e}")
        return

    print(f"📦 [CODING] Found {len(dataset)} questions. Processing...")

    # Ensure tables exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as session:
        count = 0
        skipped = 0
        
        for row in dataset:
            # 2. VALIDATION & MAPPING
            # The keys are different in this dataset:
            # 'task_id' -> slug
            # 'problem_description' -> problem_statement
            # 'starter_code' -> function_signature
            # 'input_output' -> test_cases_json
            
            # Skip if critical data is missing
            if not row.get('starter_code') or not row.get('input_output'):
                skipped += 1
                continue

            # 3. DUPLICATE CHECK
            slug = row.get('task_id', 'unknown')
            
            # Check if this question already exists
            existing = await session.execute(select(CodingQuestion).where(CodingQuestion.slug == slug))
            if existing.scalars().first():
                skipped += 1
                continue

            # 4. INSERT
            new_coding_q = CodingQuestion(
                title=row.get('task_id'), 
                slug=slug,
                difficulty=row.get('difficulty', 'Medium'),
                problem_statement=row.get('problem_description', ''),
                function_signature=row.get('starter_code', ''),
                
                # This dataset has a convenient 'input_output' column 
                # structured as [{"input": "...", "output": "..."}]
                # which fits our JSON column perfectly.
                test_cases_json=row.get('input_output') 
            )

            session.add(new_coding_q)
            count += 1
            
            if count % 100 == 0:
                await session.commit()
                print(f"   ... Inserted {count} questions")

        await session.commit()
        print(f"✅ [CODING] FINAL SUCCESS! Imported {count} questions. (Skipped {skipped} duplicates/invalid)")

if __name__ == "__main__":
    asyncio.run(seed_coding_questions())
"""
scripts/init_db.py — Run once to initialize PostgreSQL + pgvector extension + all tables

Usage:
    python scripts/init_db.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from backend.database import engine, SessionLocal, init_pgvector, Base

# Import all models so Base.metadata knows about them
from backend.models.meeting import Meeting
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.schedule import Schedule
from backend.models.followup import FollowUp
from backend.models.embedding import TranscriptEmbedding


def main():
    print("=" * 60)
    print("  AI Workflow Assistant — Database Initialization")
    print("=" * 60)

    with SessionLocal() as db:
        # 1. Enable pgvector extension
        print("\n[1/3] Enabling pgvector extension...")
        init_pgvector(db)
        print("      ✅ pgvector extension enabled.")

    # 2. Create all tables
    print("\n[2/3] Creating all tables...")
    Base.metadata.create_all(bind=engine)
    print("      ✅ Tables created:")
    for table in Base.metadata.tables:
        print(f"         - {table}")

    # 3. Create HNSW index on embeddings for fast similarity search
    print("\n[3/3] Creating HNSW vector index on transcript_embeddings...")
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_embeddings_hnsw
            ON transcript_embeddings
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """))
        conn.commit()
    print("      ✅ HNSW index created.")

    print("\n" + "=" * 60)
    print("  Database initialization complete!")
    print("  You can now start the backend: uvicorn backend.main:app --reload")
    print("=" * 60)


if __name__ == "__main__":
    main()

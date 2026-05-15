"""
SQLAlchemy async engine + session factory + pgvector extension setup
"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from backend.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency — yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_pgvector(db):
    """Enable pgvector extension if not already present."""
    db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    db.commit()

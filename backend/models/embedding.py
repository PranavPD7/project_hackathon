"""
transcript_embeddings table — vector embeddings for semantic search via pgvector
Each transcript is chunked; every chunk gets its own 1536-dim embedding row.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from backend.database import Base

EMBEDDING_DIM = 384    # all-MiniLM-L6-v2 local embedding dimension


class TranscriptEmbedding(Base):
    __tablename__ = "transcript_embeddings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)           # position of chunk in transcript
    chunk_text = Column(Text, nullable=False)               # raw text of this chunk
    embedding = Column(Vector(EMBEDDING_DIM), nullable=False)
    topic_tag = Column(String(100), nullable=True)          # e.g. "deployment", "blocker"
    created_at = Column(DateTime, default=datetime.utcnow)

    meeting = relationship("Meeting", back_populates="embeddings")

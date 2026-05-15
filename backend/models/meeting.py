"""
meetings table — stores metadata for every ingested meeting
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.database import Base


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    source = Column(String(50), default="manual")        # "teams" | "manual"
    teams_meeting_id = Column(String(255), nullable=True)
    organizer = Column(String(255), nullable=True)
    transcript_raw = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    risk_level = Column(String(20), default="Low")       # Low | Medium | High | Critical
    risk_score = Column(Float, default=0.0)
    meeting_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tasks = relationship("Task", back_populates="meeting", cascade="all, delete-orphan")
    blockers = relationship("Blocker", back_populates="meeting", cascade="all, delete-orphan")
    followups = relationship("FollowUp", back_populates="meeting", cascade="all, delete-orphan")
    embeddings = relationship("TranscriptEmbedding", back_populates="meeting", cascade="all, delete-orphan")

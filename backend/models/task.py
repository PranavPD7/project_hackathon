"""
tasks table — every action item extracted from meetings
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Float, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from backend.database import Base


class Task(Base):
    __tablename__ = "tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id = Column(UUID(as_uuid=True), ForeignKey("meetings.id"), nullable=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    owner = Column(String(255), nullable=True)
    deadline_raw = Column(String(100), nullable=True)      # "Friday", "2024-06-01"
    deadline = Column(DateTime, nullable=True)
    priority = Column(String(20), default="Medium")        # Low | Medium | High | Critical
    priority_score = Column(Float, default=0.5)
    status = Column(String(30), default="Pending")         # Pending | In Progress | Done | Blocked | Escalated
    dependency = Column(Text, nullable=True)               # comma-separated task ids / description
    escalation_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    meeting = relationship("Meeting", back_populates="tasks")
    schedules = relationship("Schedule", back_populates="task", cascade="all, delete-orphan")

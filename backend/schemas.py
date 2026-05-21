"""
Pydantic schemas — request/response models for all FastAPI endpoints
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
import uuid


# ── Meeting ──────────────────────────────────────────────────────────────────

class MeetingIngest(BaseModel):
    title: str
    transcript: str
    source: str = "manual"
    organizer: Optional[str] = None
    meeting_date: Optional[datetime] = None
    teams_meeting_id: Optional[str] = None


class MeetingResponse(BaseModel):
    id: str
    title: str
    source: str
    organizer: Optional[str]
    summary: Optional[str]
    risk_level: str
    risk_score: float
    meeting_date: Optional[datetime]
    created_at: datetime
    task_count: int = 0
    blocker_count: int = 0

    class Config:
        from_attributes = True


# ── Task ─────────────────────────────────────────────────────────────────────

class TaskCreate(BaseModel):
    title: str
    owner: Optional[str] = None
    deadline_raw: Optional[str] = None
    deadline: Optional[datetime] = None
    priority: str = "Medium"
    dependency: Optional[str] = None
    meeting_id: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    owner: Optional[str] = None
    deadline: Optional[datetime] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    dependency: Optional[str] = None


class TaskResponse(BaseModel):
    id: str
    meeting_id: Optional[str]
    title: str
    owner: Optional[str]
    deadline_raw: Optional[str]
    deadline: Optional[datetime]
    priority: str
    priority_score: float
    status: str
    dependency: Optional[str]
    escalation_count: int
    created_at: datetime

    class Config:
        from_attributes = True


# ── Blocker ───────────────────────────────────────────────────────────────────

class BlockerCreate(BaseModel):
    description: str
    severity: str = "Medium"
    meeting_id: Optional[str] = None


class BlockerResponse(BaseModel):
    id: str
    meeting_id: Optional[str]
    description: str
    severity: str
    is_recurring: bool
    recurrence_count: int
    is_resolved: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ── FollowUp ──────────────────────────────────────────────────────────────────

class FollowUpResponse(BaseModel):
    id: str
    meeting_id: Optional[str]
    follow_up_type: str
    description: str
    assignee: Optional[str]
    due_date: Optional[datetime]
    is_sent: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ── Schedule ──────────────────────────────────────────────────────────────────

class ScheduleResponse(BaseModel):
    id: str
    task_id: str
    scheduled_start: Optional[datetime]
    scheduled_end: Optional[datetime]
    priority_score: float
    is_emergency_override: bool
    override_reason: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ── AI Pipeline ──────────────────────────────────────────────────────────────

class SemanticSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)


class EmergencyOverrideRequest(BaseModel):
    reason: str
    affected_task_ids: Optional[list[str]] = None
    user: Optional[str] = None
    calendar_provider: Optional[str] = None  # "google" or "teams"
    # Optional emergency meeting to schedule immediately
    meeting_title: Optional[str] = None
    meeting_date: Optional[str] = None      # "YYYY-MM-DD"
    meeting_start_hour: Optional[int] = None # e.g. 12
    meeting_duration: Optional[int] = 60     # minutes
    meeting_attendees: Optional[list[str]] = None  # email addresses


class AgendaRequest(BaseModel):
    historical_query: Optional[str] = "recent open tasks and blockers"


# ── Graph API ────────────────────────────────────────────────────────────────

class GraphIngestRequest(BaseModel):
    user_id: str
    meeting_id: str
    meeting_title: str = "Teams Meeting"

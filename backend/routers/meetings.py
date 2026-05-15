"""
/meetings — ingest transcripts, retrieve meeting summaries
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models.meeting import Meeting
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.followup import FollowUp
from backend.schemas import MeetingIngest, MeetingResponse
from backend.services.ai_processor import AIProcessor
from backend.services.memory_service import MemoryService

router = APIRouter(prefix="/meetings", tags=["Meetings"])
_ai = AIProcessor()
_memory = MemoryService()


def _parse_deadline(raw: str | None) -> datetime | None:
    """Best-effort parse of deadline strings like 'Friday', '2024-06-01'."""
    if not raw:
        return None
    from dateutil.parser import parse as dateparse
    try:
        return dateparse(raw, fuzzy=True)
    except Exception:
        return None


@router.post("/ingest", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
def ingest_meeting(payload: MeetingIngest, db: Session = Depends(get_db)):
    """
    Full AI pipeline:
    1. Summarize transcript
    2. Extract tasks / blockers / risk
    3. Store everything in PostgreSQL
    4. Store embeddings in pgvector
    5. Generate follow-ups
    """
    import traceback as _tb
    try:
        return _ingest_impl(payload, db)
    except Exception as exc:
        _tb.print_exc()
        raise HTTPException(status_code=500, detail=str(exc))


def _ingest_impl(payload: MeetingIngest, db: Session):
    # ── Step 1: AI processing ───────────────────────────────────────────
    summary = _ai.summarize(payload.transcript)
    extracted = _ai.extract_structured_data(payload.transcript)

    # ── Step 2: Save meeting ────────────────────────────────────────────
    meeting = Meeting(
        title=payload.title,
        source=payload.source,
        teams_meeting_id=payload.teams_meeting_id,
        organizer=payload.organizer,
        transcript_raw=payload.transcript,
        summary=summary,
        risk_level=extracted.get("risk_level", "Low"),
        risk_score=float(extracted.get("risk_score", 0.0)),
        meeting_date=payload.meeting_date or datetime.utcnow(),
    )
    db.add(meeting)
    db.flush()   # get meeting.id before committing

    # ── Step 3: Save tasks ──────────────────────────────────────────────
    for t in extracted.get("tasks", []):
        task = Task(
            meeting_id=meeting.id,
            title=t.get("task", "Untitled task"),
            owner=t.get("owner"),
            deadline_raw=t.get("deadline"),
            deadline=_parse_deadline(t.get("deadline")),
            priority=t.get("priority", "Medium"),
            dependency=t.get("dependency"),
        )
        db.add(task)

    # ── Step 4: Save blockers ───────────────────────────────────────────
    for b in extracted.get("blockers", []):
        blocker = Blocker(
            meeting_id=meeting.id,
            description=b.get("description", ""),
            severity=b.get("severity", "Medium"),
        )
        db.add(blocker)

    db.commit()
    db.refresh(meeting)

    # ── Step 5: Embeddings (after commit so meeting.id is stable) ───────
    try:
        _memory.store_transcript_embeddings(db, meeting.id, payload.transcript)
    except Exception as emb_err:
        import logging
        logging.warning("Embedding storage skipped (no embedding model?): %s", emb_err)

    # ── Step 6: Follow-ups ──────────────────────────────────────────────
    tasks_list = [{"task": t.title, "owner": t.owner, "deadline": str(t.deadline)} for t in meeting.tasks]
    blockers_list = [{"description": b.description, "severity": b.severity} for b in meeting.blockers]
    followups_data = _ai.generate_followups(summary, tasks_list, blockers_list)
    for fu in followups_data:
        followup = FollowUp(
            meeting_id=meeting.id,
            follow_up_type=fu.get("type", "sync"),
            description=fu.get("description", ""),
            assignee=fu.get("assignee"),
            due_date=_parse_deadline(fu.get("due_date")),
        )
        db.add(followup)
    db.commit()
    db.refresh(meeting)

    return MeetingResponse(
        id=str(meeting.id),
        title=meeting.title,
        source=meeting.source,
        organizer=meeting.organizer,
        summary=meeting.summary,
        risk_level=meeting.risk_level,
        risk_score=meeting.risk_score,
        meeting_date=meeting.meeting_date,
        created_at=meeting.created_at,
        task_count=len(meeting.tasks),
        blocker_count=len(meeting.blockers),
    )


@router.get("/", response_model=list[MeetingResponse])
def list_meetings(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    meetings = db.query(Meeting).order_by(Meeting.created_at.desc()).offset(skip).limit(limit).all()
    return [
        MeetingResponse(
            id=str(m.id), title=m.title, source=m.source, organizer=m.organizer,
            summary=m.summary, risk_level=m.risk_level, risk_score=m.risk_score,
            meeting_date=m.meeting_date, created_at=m.created_at,
            task_count=len(m.tasks), blocker_count=len(m.blockers),
        )
        for m in meetings
    ]


@router.get("/{meeting_id}", response_model=MeetingResponse)
def get_meeting(meeting_id: str, db: Session = Depends(get_db)):
    m = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return MeetingResponse(
        id=str(m.id), title=m.title, source=m.source, organizer=m.organizer,
        summary=m.summary, risk_level=m.risk_level, risk_score=m.risk_score,
        meeting_date=m.meeting_date, created_at=m.created_at,
        task_count=len(m.tasks), blocker_count=len(m.blockers),
    )


@router.get("/{meeting_id}/agenda")
def get_next_agenda(meeting_id: str, db: Session = Depends(get_db)):
    m = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    open_tasks = [{"task": t.title, "owner": t.owner, "status": t.status} for t in m.tasks if t.status != "Done"]
    blockers = [{"description": b.description, "severity": b.severity} for b in m.blockers if not b.is_resolved]
    historical = _memory.get_historical_context(db, m.title)
    agenda = _ai.generate_agenda(open_tasks, blockers, historical)
    return {"meeting_id": meeting_id, "agenda": agenda}

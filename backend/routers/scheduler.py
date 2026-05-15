"""
/scheduler — reprioritize, emergency override, deadline risk, schedule suggestions
"""
from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from backend.database import get_db
from backend.services.scheduler import SchedulingEngine
from backend.schemas import EmergencyOverrideRequest

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])


class RecoveryRequest(BaseModel):
    resolved_task_ids: list[str]
    top_n: Optional[int] = 5


@router.post("/reprioritize")
def reprioritize(db: Session = Depends(get_db)):
    """Recompute and return priority scores for all pending tasks."""
    engine = SchedulingEngine(db)
    ranked = engine.reprioritize_all()
    return {"ranked_tasks": ranked, "count": len(ranked)}


@router.post("/emergency-override")
def emergency_override(payload: EmergencyOverrideRequest, db: Session = Depends(get_db)):
    """Trigger emergency override — sets critical tasks to max priority."""
    engine = SchedulingEngine(db)
    overridden = engine.emergency_override(payload.reason, payload.affected_task_ids)
    return {"overridden_task_ids": overridden, "reason": payload.reason}


@router.get("/deadline-risks")
def deadline_risks(db: Session = Depends(get_db)):
    """Return all tasks at deadline risk and auto-create follow-up reminders."""
    engine = SchedulingEngine(db)
    at_risk = engine.check_deadline_risks()
    return {"at_risk_tasks": at_risk, "count": len(at_risk)}


@router.get("/escalations")
def escalations(db: Session = Depends(get_db)):
    """Find and escalate recurring blockers."""
    engine = SchedulingEngine(db)
    escalated = engine.escalate_recurring_blockers()
    return {"escalated_blockers": escalated, "count": len(escalated)}


@router.get("/suggest-schedule")
def suggest_schedule(top_n: int = 5, db: Session = Depends(get_db)):
    """Suggest schedule slots for the top-N priority tasks."""
    engine = SchedulingEngine(db)
    suggestions = engine.suggest_schedule(top_n=top_n)
    return {"schedule_suggestions": suggestions}


@router.post("/post-emergency-recovery")
def post_emergency_recovery(payload: RecoveryRequest, db: Session = Depends(get_db)):
    """
    Full one-call recovery after an emergency is resolved:
    - Marks resolved tasks as Done
    - Cleans up overridden/cancelled schedule slots
    - Recomputes all priority scores
    - Generates a fresh schedule for remaining tasks
    - Runs deadline risk check
    - Creates a recovery notification follow-up
    """
    engine = SchedulingEngine(db)
    report = engine.post_emergency_recovery(
        resolved_task_ids=payload.resolved_task_ids,
        top_n=payload.top_n,
    )
    return report

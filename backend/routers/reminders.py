"""
/reminders — Check deadline alerts and send email notifications.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.services.reminder_service import (
    get_upcoming_deadline_tasks,
    get_overdue_tasks,
    send_reminder_email,
    build_reminder_html,
)
from backend.services.team_directory import lookup_email

router = APIRouter(prefix="/reminders", tags=["Reminders"])


@router.get("/check")
def check_reminders(user: str | None = None, hours_ahead: int = 24, db: Session = Depends(get_db)):
    """Check for tasks with approaching or passed deadlines."""
    upcoming = get_upcoming_deadline_tasks(db, hours_ahead=hours_ahead, user=user)
    overdue = get_overdue_tasks(db, user=user)

    return {
        "upcoming": upcoming,
        "overdue": overdue,
        "total_alerts": len(upcoming) + len(overdue),
    }


@router.post("/send")
def send_reminders(payload: dict, db: Session = Depends(get_db)):
    """
    Send email reminders for upcoming/overdue tasks.
    Input: {"user": "Pranav", "email": "pranavp.dambal@gmail.com"} 
    If email not provided, looks up from team directory.
    """
    user = payload.get("user", "").strip()
    email = payload.get("email", "").strip()

    if not email and user:
        email = lookup_email(user)
    if not email:
        return {"success": False, "error": "No email found. Provide email or add to team directory."}

    upcoming = get_upcoming_deadline_tasks(db, hours_ahead=24, user=user)
    overdue = get_overdue_tasks(db, user=user)

    results = []

    if overdue:
        html = build_reminder_html(overdue, "overdue")
        result = send_reminder_email(email, f"🚨 {len(overdue)} Overdue Task(s) — Action Required", html)
        results.append({"type": "overdue", "tasks": len(overdue), **result})

    if upcoming:
        html = build_reminder_html(upcoming, "upcoming")
        result = send_reminder_email(email, f"⏰ {len(upcoming)} Task(s) Due Within 24 Hours", html)
        results.append({"type": "upcoming", "tasks": len(upcoming), **result})

    if not overdue and not upcoming:
        return {"success": True, "message": "No reminders to send — all tasks are on track!", "results": []}

    return {"success": True, "results": results}

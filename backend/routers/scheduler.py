"""
/scheduler — reprioritize, emergency override, deadline risk, schedule suggestions
"""
import json
import traceback
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from backend.database import get_db
from backend.services.scheduler import SchedulingEngine
from backend.schemas import EmergencyOverrideRequest
from backend.models.task import Task
from backend.services.ai_processor import AIProcessor, _chat

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])
_ai = AIProcessor()


class RecoveryRequest(BaseModel):
    resolved_task_ids: list[str]
    top_n: Optional[int] = 5


def _get_calendar_events(provider: str | None) -> list[dict]:
    """Fetch current calendar events from the user's connected provider."""
    events = []
    if provider in (None, "google"):
        try:
            from backend.services.google_calendar import is_authenticated, list_events
            if is_authenticated():
                events.extend(list_events() or [])
        except Exception:
            pass
    if provider in (None, "teams"):
        try:
            from backend.services.ms_teams import is_authenticated, list_events
            if is_authenticated():
                evts = list_events() or []
                for e in evts:
                    e.setdefault("provider", "teams")
                events.extend(evts)
        except Exception:
            pass
    return events


def _execute_emergency_replan(
    user: str,
    reason: str,
    emergency_tasks: list[dict],
    calendar_events: list[dict],
    db: Session,
    provider: str | None,
) -> dict:
    """Use AI to restructure user's schedule to accommodate the emergency task."""

    # Get all pending tasks
    all_tasks = (
        db.query(Task)
        .filter(Task.owner.ilike(f"%{user}%"), Task.status.notin_(["Done"]))
        .order_by(Task.priority_score.desc())
        .all()
    )
    task_lines = []
    for t in all_tasks:
        dl = t.deadline.strftime("%Y-%m-%d %H:%M") if t.deadline else "no deadline"
        tag = " ⚡ EMERGENCY" if str(t.id) in [et["task_id"] for et in emergency_tasks] else ""
        task_lines.append(
            f'- "{t.title}" | owner:{t.owner} | priority:{t.priority} | '
            f"score:{t.priority_score:.2f} | deadline:{dl}{tag}"
        )
    task_text = "\n".join(task_lines) or "No tasks found."

    event_lines = []
    for e in calendar_events:
        prov = e.get("provider", "google")
        event_lines.append(
            f'- [{prov}] "{e.get("summary", "Untitled")}" | '
            f'{e.get("start", "?")} → {e.get("end", "?")}'
            f' | id:{e.get("id", "?")}'
        )
    event_text = "\n".join(event_lines) or "No calendar events."

    cal = provider or "google"

    system = f"""You are an emergency schedule restructuring AI for {user}.
Today is {datetime.now().strftime('%A, %B %d, %Y %H:%M')}.

AN EMERGENCY HAS BEEN TRIGGERED:
>>> {reason} <<<

The following tasks are now EMERGENCY PRIORITY and MUST be accommodated IMMEDIATELY:
{json.dumps(emergency_tasks, indent=2)}

CURRENT CALENDAR:
{event_text}

CURRENT TASKS:
{task_text}

YOUR JOB:
1. Create a restructured schedule that fits the emergency task(s) into the EARLIEST available slot
2. If the emergency conflicts with existing meetings, cancel or reschedule them
3. Non-critical meetings CAN be moved or cancelled. Critical ones should be kept.
4. After accommodating the emergency, re-fit remaining high-priority tasks

OUTPUT FORMAT — return ONLY a JSON object (no markdown, no explanation):
{{
  "impact_summary": "Brief description of what changed",
  "actions": [
    {{"action": "cancel_meeting", "event_id": "...", "title": "...", "calendar": "{cal}"}},
    {{"action": "reschedule_meeting", "event_id": "...", "new_date": "YYYY-MM-DD", "new_start_hour": 14, "calendar": "{cal}"}},
    {{"action": "focus_block", "task_title": "EMERGENCY: ...", "date": "YYYY-MM-DD", "start_hour": 9, "duration_minutes": 120, "calendar": "{cal}"}},
    {{"action": "focus_block", "task_title": "...", "date": "YYYY-MM-DD", "start_hour": 11, "duration_minutes": 60, "calendar": "{cal}"}}
  ],
  "risks": ["any deadline risks caused by the reshuffle"]
}}

RULES:
- Emergency tasks ALWAYS go first (earliest slots)
- Only cancel/reschedule if there's a genuine conflict
- Use "focus_block" for work blocks, "schedule_meeting" only if the task requires collaboration
- Each action gets its own entry in the array
- Output ONLY the JSON, nothing else"""

    raw = _chat(system=system, user="Restructure my schedule for the emergency.", temperature=0.1)

    # Parse the AI response
    try:
        # Strip markdown fences if present
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0]
        result = json.loads(cleaned)
        return result
    except Exception:
        return {"impact_summary": "AI replan could not be parsed", "actions": [], "risks": [], "raw": raw}


def _execute_calendar_actions(actions: list[dict], user: str) -> list[dict]:
    """Execute calendar actions (cancel, reschedule, create blocks) from the AI replan."""
    results = []
    for cmd in actions:
        action = cmd.get("action", "")
        try:
            cal = cmd.get("calendar", "google")
            if action == "cancel_meeting":
                event_id = cmd.get("event_id", "")
                title = cmd.get("title", "")
                deleted = False
                if cal == "google":
                    from backend.services.google_calendar import is_authenticated, delete_event
                    if is_authenticated():
                        delete_event(event_id)
                        deleted = True
                elif cal == "teams":
                    from backend.services.ms_teams import is_authenticated, delete_event
                    if is_authenticated():
                        delete_event(event_id)
                        deleted = True
                results.append({"action": "cancel_meeting", "title": title, "success": deleted})

            elif action == "reschedule_meeting":
                event_id = cmd.get("event_id", "")
                new_date = cmd.get("new_date", "")
                new_hour = cmd.get("new_start_hour", 10)
                duration = cmd.get("duration_minutes", 60)
                title = cmd.get("title", "Rescheduled Meeting")
                start_dt = datetime.strptime(f"{new_date} {new_hour}:00", "%Y-%m-%d %H:%M")
                end_dt = start_dt + timedelta(minutes=duration)
                rescheduled = False
                # Reschedule = delete old + create new
                if cal == "google":
                    from backend.services.google_calendar import is_authenticated, delete_event, create_event
                    if is_authenticated():
                        try:
                            delete_event(event_id)
                        except Exception:
                            pass
                        create_event(title, start_dt.isoformat(), end_dt.isoformat())
                        rescheduled = True
                elif cal == "teams":
                    from backend.services.ms_teams import is_authenticated, delete_event, create_event
                    if is_authenticated():
                        try:
                            delete_event(event_id)
                        except Exception:
                            pass
                        create_event(title, start_dt.isoformat(), end_dt.isoformat())
                        rescheduled = True
                results.append({"action": "reschedule_meeting", "title": title, "new_start": start_dt.isoformat(), "success": rescheduled})

            elif action == "focus_block":
                task_title = cmd.get("task_title", "Emergency Work")
                date_str = cmd.get("date", datetime.now().strftime("%Y-%m-%d"))
                start_hour = cmd.get("start_hour", 9)
                duration = cmd.get("duration_minutes", 60)
                start_dt = datetime.strptime(f"{date_str} {start_hour}:00", "%Y-%m-%d %H:%M")
                end_dt = start_dt + timedelta(minutes=duration)
                created = False
                if cal == "google":
                    from backend.services.google_calendar import is_authenticated, create_event
                    if is_authenticated():
                        create_event(task_title, start_dt.isoformat(), end_dt.isoformat())
                        created = True
                elif cal == "teams":
                    from backend.services.ms_teams import is_authenticated, create_event
                    if is_authenticated():
                        create_event(task_title, start_dt.isoformat(), end_dt.isoformat())
                        created = True
                results.append({"action": "focus_block", "title": task_title, "start": start_dt.isoformat(), "success": created})

            elif action == "schedule_meeting":
                title = cmd.get("title", "Meeting")
                date_str = cmd.get("date", datetime.now().strftime("%Y-%m-%d"))
                start_hour = cmd.get("start_hour", 10)
                duration = cmd.get("duration_minutes", 60)
                start_dt = datetime.strptime(f"{date_str} {start_hour}:00", "%Y-%m-%d %H:%M")
                end_dt = start_dt + timedelta(minutes=duration)
                attendees = cmd.get("attendees", [])
                created = False
                if cal == "google":
                    from backend.services.google_calendar import is_authenticated, create_event
                    if is_authenticated():
                        create_event(title, start_dt.isoformat(), end_dt.isoformat(), attendees=attendees, add_meet_link=True)
                        created = True
                elif cal == "teams":
                    from backend.services.ms_teams import is_authenticated, create_event
                    if is_authenticated():
                        create_event(title, start_dt.isoformat(), end_dt.isoformat(), attendees=attendees)
                        created = True
                results.append({"action": "schedule_meeting", "title": title, "start": start_dt.isoformat(), "success": created})

        except Exception as e:
            results.append({"action": action, "error": str(e), "success": False})
    return results


@router.post("/reprioritize")
def reprioritize(db: Session = Depends(get_db)):
    """Recompute and return priority scores for all pending tasks."""
    engine = SchedulingEngine(db)
    ranked = engine.reprioritize_all()
    return {"ranked_tasks": ranked, "count": len(ranked)}


@router.post("/emergency-override")
def emergency_override(payload: EmergencyOverrideRequest, db: Session = Depends(get_db)):
    """
    Trigger emergency override:
    1. Creates an emergency task assigned to the user
    2. Sets critical tasks to max priority (internal DB)
    3. Schedules emergency meeting on user's real calendar (if specified)
    4. AI restructures the rest of the schedule around the emergency
    5. Executes calendar changes (cancel/reschedule conflicts, create emergency blocks)
    6. Sends email briefing to the affected user
    """
    user = payload.user
    provider = payload.calendar_provider

    # Step 0: Create a new emergency task assigned to the tagged user
    new_task_id = None
    if user:
        emergency_title = f"🚨 EMERGENCY: {payload.reason}"
        if payload.meeting_title:
            emergency_title = f"🚨 EMERGENCY: {payload.meeting_title} — {payload.reason}"
        new_task = Task(
            title=emergency_title,
            owner=user,
            priority="Critical",
            priority_score=1.0,
            status="In Progress",
        )
        # Set deadline to meeting time if provided
        if payload.meeting_date and payload.meeting_start_hour is not None:
            new_task.deadline = datetime.strptime(
                f"{payload.meeting_date} {payload.meeting_start_hour}:00", "%Y-%m-%d %H:%M"
            )
            new_task.deadline_raw = f"{payload.meeting_date} {payload.meeting_start_hour}:00"
        db.add(new_task)
        db.flush()  # get the ID
        new_task_id = str(new_task.id)

        # Include this new task in affected_task_ids for the override
        if payload.affected_task_ids:
            payload.affected_task_ids.append(new_task_id)
        else:
            payload.affected_task_ids = [new_task_id]

    engine = SchedulingEngine(db)
    overridden = engine.emergency_override(payload.reason, payload.affected_task_ids)

    replan_result = {}
    calendar_actions = []
    email_result = {}
    emergency_meeting = {}

    # Step 1: Schedule the emergency meeting on real calendar (if manager specified one)
    if user and payload.meeting_title and payload.meeting_date and payload.meeting_start_hour is not None:
        cal = provider or "google"
        start_dt = datetime.strptime(
            f"{payload.meeting_date} {payload.meeting_start_hour}:00", "%Y-%m-%d %H:%M"
        )
        end_dt = start_dt + timedelta(minutes=payload.meeting_duration or 60)
        attendees = payload.meeting_attendees or []

        # Look up the affected user's email and add them as attendee
        try:
            from backend.services.team_directory import lookup_email
            user_email = lookup_email(user)
            if user_email and user_email not in attendees:
                attendees.append(user_email)
        except Exception:
            pass

        try:
            if cal == "google":
                from backend.services.google_calendar import is_authenticated, create_event
                if is_authenticated():
                    result = create_event(
                        f"🚨 EMERGENCY: {payload.meeting_title}",
                        start_dt.isoformat(), end_dt.isoformat(),
                        attendees=attendees, add_meet_link=True,
                    )
                    emergency_meeting = {
                        "title": f"🚨 EMERGENCY: {payload.meeting_title}",
                        "start": start_dt.isoformat(),
                        "end": end_dt.isoformat(),
                        "provider": "google",
                        "success": True,
                    }
            elif cal == "teams":
                from backend.services.ms_teams import is_authenticated, create_event
                if is_authenticated():
                    result = create_event(
                        f"🚨 EMERGENCY: {payload.meeting_title}",
                        start_dt.isoformat(), end_dt.isoformat(),
                        attendees=attendees,
                    )
                    emergency_meeting = {
                        "title": f"🚨 EMERGENCY: {payload.meeting_title}",
                        "start": start_dt.isoformat(),
                        "end": end_dt.isoformat(),
                        "provider": "teams",
                        "success": True,
                    }
        except Exception as e:
            emergency_meeting = {"error": str(e), "success": False}

    # Step 2: AI replan — restructure remaining schedule around the emergency
    if user and (overridden or emergency_meeting.get("success")):
        emergency_tasks = []
        for tid in overridden:
            task = db.query(Task).filter(Task.id == tid).first()
            if task:
                emergency_tasks.append({
                    "task_id": str(task.id),
                    "title": task.title,
                    "owner": task.owner,
                    "priority": "Critical",
                    "deadline": str(task.deadline) if task.deadline else None,
                })

        # Re-fetch calendar (now includes the emergency meeting we just created)
        events = _get_calendar_events(provider)

        try:
            replan_result = _execute_emergency_replan(
                user, payload.reason, emergency_tasks, events, db, provider,
            )

            ai_actions = replan_result.get("actions", [])
            if ai_actions:
                calendar_actions = _execute_calendar_actions(ai_actions, user)
        except Exception as e:
            traceback.print_exc()
            replan_result = {"error": str(e)}

        # Step 3: Send email briefing
        try:
            from backend.services.reminder_service import send_schedule_briefing
            from backend.services.team_directory import lookup_email
            email = lookup_email(user)
            if email:
                result = send_schedule_briefing(email, db, is_replan=True)
                if result.get("success"):
                    email_result = {"sent_to": email, "success": True}
        except Exception as e:
            email_result = {"error": str(e), "success": False}

    return {
        "emergency_task_id": new_task_id,
        "overridden_task_ids": overridden,
        "reason": payload.reason,
        "emergency_meeting": emergency_meeting,
        "replan": {
            "impact_summary": replan_result.get("impact_summary", ""),
            "risks": replan_result.get("risks", []),
        },
        "calendar_actions": calendar_actions,
        "email_briefing": email_result,
    }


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

"""
Reminder Service — Checks for tasks approaching deadlines and sends Gmail notifications.
Uses the existing Google OAuth token to send emails via Gmail API.
"""
import base64
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from sqlalchemy.orm import Session
from backend.models.task import Task


def get_upcoming_deadline_tasks(db: Session, hours_ahead: int = 24, user: str | None = None) -> list[dict]:
    """Get tasks with deadlines within the next N hours."""
    now = datetime.now()
    cutoff = now + timedelta(hours=hours_ahead)

    q = db.query(Task).filter(
        Task.status.notin_(["Done"]),
        Task.deadline.isnot(None),
        Task.deadline <= cutoff,
        Task.deadline >= now,
    )
    if user:
        q = q.filter(Task.owner.ilike(f"%{user}%"))

    tasks = q.order_by(Task.deadline.asc()).all()
    results = []
    for t in tasks:
        hours_left = (t.deadline - now).total_seconds() / 3600
        results.append({
            "id": str(t.id),
            "title": t.title,
            "owner": t.owner or "unassigned",
            "priority": t.priority,
            "deadline": t.deadline.isoformat(),
            "hours_left": round(hours_left, 1),
            "status": t.status,
        })
    return results


def get_overdue_tasks(db: Session, user: str | None = None) -> list[dict]:
    """Get tasks that are past their deadline and not done."""
    now = datetime.now()

    q = db.query(Task).filter(
        Task.status.notin_(["Done"]),
        Task.deadline.isnot(None),
        Task.deadline < now,
    )
    if user:
        q = q.filter(Task.owner.ilike(f"%{user}%"))

    tasks = q.order_by(Task.deadline.asc()).all()
    results = []
    for t in tasks:
        hours_overdue = (now - t.deadline).total_seconds() / 3600
        results.append({
            "id": str(t.id),
            "title": t.title,
            "owner": t.owner or "unassigned",
            "priority": t.priority,
            "deadline": t.deadline.isoformat(),
            "hours_overdue": round(hours_overdue, 1),
            "status": t.status,
        })
    return results


def send_reminder_email(recipient_email: str, subject: str, body: str) -> dict:
    """Send an email reminder via Gmail API using existing OAuth credentials."""
    from backend.services.google_calendar import get_credentials

    creds = get_credentials()
    if not creds:
        return {"success": False, "error": "Google not authenticated. Connect via Calendar page first."}

    try:
        from googleapiclient.discovery import build

        service = build("gmail", "v1", credentials=creds)

        message = MIMEText(body, "html")
        message["to"] = recipient_email
        message["subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

        sent = service.users().messages().send(
            userId="me",
            body={"raw": raw}
        ).execute()

        return {"success": True, "message_id": sent.get("id")}
    except Exception as e:
        return {"success": False, "error": str(e)}


def build_reminder_html(tasks: list[dict], reminder_type: str = "upcoming") -> str:
    """Build an HTML email body for deadline reminders."""
    if reminder_type == "overdue":
        header = "🚨 Overdue Task Alert"
        intro = "The following tasks have passed their deadline:"
    else:
        header = "⏰ Deadline Approaching"
        intro = "The following tasks are due soon:"

    rows = ""
    for t in tasks:
        time_info = f"{t.get('hours_left', 0):.0f}h left" if "hours_left" in t else f"{t.get('hours_overdue', 0):.0f}h overdue"
        rows += f"""
        <tr>
            <td style="padding:8px;border-bottom:1px solid #eee"><strong>{t['title']}</strong></td>
            <td style="padding:8px;border-bottom:1px solid #eee">{t['priority']}</td>
            <td style="padding:8px;border-bottom:1px solid #eee">{t['deadline'][:10]}</td>
            <td style="padding:8px;border-bottom:1px solid #eee">{time_info}</td>
        </tr>"""

    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto">
        <h2 style="color:#e74c3c">{header}</h2>
        <p>{intro}</p>
        <table style="width:100%;border-collapse:collapse">
            <tr style="background:#f8f9fa">
                <th style="padding:8px;text-align:left">Task</th>
                <th style="padding:8px;text-align:left">Priority</th>
                <th style="padding:8px;text-align:left">Deadline</th>
                <th style="padding:8px;text-align:left">Time</th>
            </tr>
            {rows}
        </table>
        <p style="margin-top:20px;color:#666">— AI Workflow Orchestration Assistant</p>
    </div>
    """


def build_schedule_briefing_html(events: list[dict], upcoming_tasks: list[dict], is_replan: bool = False) -> str:
    """Build a daily briefing email with scheduled events and due tasks."""
    header = "🔄 Schedule Updated" if is_replan else "📅 Your Schedule is Set"
    intro = "Your schedule has been restructured due to a change:" if is_replan else "Here's your planned schedule:"

    # Calendar events section
    event_rows = ""
    for ev in events:
        meet_link = ev.get("meet_link", "")
        meet_html = f' <a href="{meet_link}" style="color:#1a73e8">[Join Meet]</a>' if meet_link else ""
        start = ev.get("start", "")[:16].replace("T", " ")
        end = ev.get("end", "")[:16].split("T")[1] if "T" in ev.get("end", "") else ""
        event_rows += f"""
        <tr>
            <td style="padding:8px;border-bottom:1px solid #eee"><strong>{ev.get('summary', '')}</strong>{meet_html}</td>
            <td style="padding:8px;border-bottom:1px solid #eee">{start} → {end}</td>
        </tr>"""

    # Due tasks section
    task_rows = ""
    for t in upcoming_tasks:
        task_rows += f"""
        <tr>
            <td style="padding:8px;border-bottom:1px solid #eee">{t['title']}</td>
            <td style="padding:8px;border-bottom:1px solid #eee">{t.get('priority', '')}</td>
            <td style="padding:8px;border-bottom:1px solid #eee">{t.get('deadline', '')[:10]}</td>
        </tr>"""

    tasks_section = ""
    if task_rows:
        tasks_section = f"""
        <h3 style="color:#e67e22;margin-top:20px">⚠️ Tasks Due Within 24h</h3>
        <table style="width:100%;border-collapse:collapse">
            <tr style="background:#f8f9fa">
                <th style="padding:8px;text-align:left">Task</th>
                <th style="padding:8px;text-align:left">Priority</th>
                <th style="padding:8px;text-align:left">Deadline</th>
            </tr>
            {task_rows}
        </table>"""

    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto">
        <h2 style="color:#1a73e8">{header}</h2>
        <p>{intro}</p>
        <h3 style="color:#333;margin-top:20px">📆 Calendar Blocks</h3>
        <table style="width:100%;border-collapse:collapse">
            <tr style="background:#f8f9fa">
                <th style="padding:8px;text-align:left">Event</th>
                <th style="padding:8px;text-align:left">Time</th>
            </tr>
            {event_rows}
        </table>
        {tasks_section}
        <p style="margin-top:20px;color:#666">— AI Workflow Orchestration Assistant</p>
    </div>
    """


def send_schedule_briefing(recipient_email: str, db: Session, is_replan: bool = False):
    """Send a schedule briefing email after AI creates/updates calendar events."""
    events = []

    # Gather Google Calendar events
    try:
        from backend.services.google_calendar import is_authenticated as gcal_auth, list_events as gcal_list
        if gcal_auth():
            events.extend(gcal_list() or [])
    except Exception:
        pass

    # Gather Teams/Outlook Calendar events
    try:
        from backend.services.ms_teams import is_authenticated as teams_auth, list_events as teams_list
        if teams_auth():
            teams_evts = teams_list() or []
            # Tag so the HTML can distinguish
            for e in teams_evts:
                e["provider"] = "teams"
            events.extend(teams_evts)
    except Exception:
        pass

    if not events:
        return {"success": False, "error": "No events to send"}

    upcoming = get_upcoming_deadline_tasks(db, hours_ahead=24)

    subject = "🔄 Schedule Updated — Check Your New Plan" if is_replan else "📅 Your Schedule is Ready"
    html = build_schedule_briefing_html(events, upcoming, is_replan=is_replan)

    return send_reminder_email(recipient_email, subject, html)


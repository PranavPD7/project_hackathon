"""
/planner — Personal daily/weekly planning & schedule generation.
Generates a personalized plan for a specific user based on their tasks.
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.services.ai_processor import AIProcessor
from backend.services.scheduler import compute_priority_score

router = APIRouter(prefix="/planner", tags=["Personal Planner"])
_ai = AIProcessor()


@router.post("/my-plan")
def generate_personal_plan(payload: dict, db: Session = Depends(get_db)):
    """
    Generate a personalized daily plan for a user.
    Input: {"user": "Pranav", "hours_available": 8}
    Output: Time-blocked schedule with rationale.
    """
    user = payload.get("user", "").strip()
    hours = payload.get("hours_available", 8)

    if not user:
        raise HTTPException(status_code=400, detail="user is required")

    # Get user's pending tasks ordered by priority score
    tasks = (
        db.query(Task)
        .filter(Task.owner.ilike(f"%{user}%"), Task.status.notin_(["Done"]))
        .order_by(Task.priority_score.desc())
        .all()
    )

    if not tasks:
        return {
            "user": user,
            "plan": "No pending tasks found. You're all caught up!",
            "tasks_count": 0,
            "schedule": [],
        }

    # Recalculate scores
    for t in tasks:
        t.priority_score = compute_priority_score(t)
    db.commit()
    tasks.sort(key=lambda t: t.priority_score, reverse=True)

    # Get blockers
    blockers = db.query(Blocker).filter(Blocker.is_resolved == False).limit(10).all()
    blocker_text = "\n".join(f"- [{b.severity}] {b.description}" for b in blockers) or "None"

    # Build task list for AI
    task_lines = []
    for t in tasks:
        dl = t.deadline.strftime("%Y-%m-%d %H:%M") if t.deadline else "no deadline"
        dep = f" (blocked by: {t.dependency})" if t.dependency else ""
        task_lines.append(
            f"- \"{t.title}\" | priority:{t.priority} | score:{t.priority_score:.2f} | "
            f"deadline:{dl} | status:{t.status}{dep}"
        )
    task_text = "\n".join(task_lines)

    system = f"""You are a personal productivity AI assistant for {user}.
Today is {datetime.utcnow().strftime('%A, %B %d, %Y')}.
Available working hours: {hours} hours.

Generate a personalized daily plan that:
1. Prioritizes tasks by their score (higher = more important)
2. Accounts for deadlines (closest first if scores are similar)
3. Groups related tasks together for focus blocks
4. Includes short breaks between focus blocks
5. Flags any blockers that might prevent progress
6. Suggests realistic time estimates for each task

Return a structured plan in this format:
- Start with a brief motivational overview (1-2 sentences)
- Then a time-blocked schedule (e.g., "9:00-10:30: Focus on [task]")
- End with key warnings/blockers to watch out for

Be realistic — don't overschedule. Leave buffer time.

Active blockers that may affect work:
{blocker_text}"""

    plan = _ai._direct_chat(system, f"Here are my tasks:\n{task_text}\n\nPlan my day.")

    return {
        "user": user,
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "hours_available": hours,
        "tasks_count": len(tasks),
        "plan": plan,
        "tasks_summary": [
            {
                "title": t.title,
                "priority": t.priority,
                "score": t.priority_score,
                "deadline": t.deadline.isoformat() if t.deadline else None,
                "status": t.status,
            }
            for t in tasks[:10]
        ],
    }


@router.post("/weekly-plan")
def generate_weekly_plan(payload: dict, db: Session = Depends(get_db)):
    """
    Generate a weekly plan distributing tasks across days.
    Input: {"user": "Pranav", "hours_per_day": 6}
    """
    user = payload.get("user", "").strip()
    hours_per_day = payload.get("hours_per_day", 6)

    if not user:
        raise HTTPException(status_code=400, detail="user is required")

    tasks = (
        db.query(Task)
        .filter(Task.owner.ilike(f"%{user}%"), Task.status.notin_(["Done"]))
        .order_by(Task.priority_score.desc())
        .all()
    )

    if not tasks:
        return {"user": user, "plan": "No pending tasks. Enjoy your week!", "tasks_count": 0}

    for t in tasks:
        t.priority_score = compute_priority_score(t)
    db.commit()
    tasks.sort(key=lambda t: t.priority_score, reverse=True)

    task_lines = []
    for t in tasks:
        dl = t.deadline.strftime("%Y-%m-%d") if t.deadline else "no deadline"
        task_lines.append(
            f"- \"{t.title}\" | priority:{t.priority} | score:{t.priority_score:.2f} | deadline:{dl}"
        )
    task_text = "\n".join(task_lines)

    system = f"""You are a personal productivity AI for {user}.
Today is {datetime.utcnow().strftime('%A, %B %d, %Y')}.
Available: {hours_per_day} hours per day, Mon-Fri.

Create a WEEKLY plan that:
1. Distributes tasks across the week based on priority and deadlines
2. Front-loads high-priority items (Monday/Tuesday)
3. Keeps Friday lighter for reviews and wrap-up
4. Groups related tasks on the same day
5. Accounts for deadlines (if deadline is Wednesday, schedule before that)

Format as:
**Monday:** [tasks + time blocks]
**Tuesday:** [tasks + time blocks]
...
**Friday:** [tasks + time blocks]

End with overall strategy notes."""

    plan = _ai._direct_chat(system, f"My tasks:\n{task_text}\n\nPlan my week.")

    return {
        "user": user,
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "hours_per_day": hours_per_day,
        "tasks_count": len(tasks),
        "plan": plan,
    }


@router.get("/my-status")
def get_personal_status(user: str, db: Session = Depends(get_db)):
    """Quick personal status: pending tasks, blockers, upcoming deadlines."""
    tasks = (
        db.query(Task)
        .filter(Task.owner.ilike(f"%{user}%"))
        .all()
    )

    pending = [t for t in tasks if t.status == "Pending"]
    in_progress = [t for t in tasks if t.status == "In Progress"]
    done = [t for t in tasks if t.status == "Done"]

    # Upcoming deadlines (next 3 days)
    now = datetime.utcnow()
    from datetime import timedelta
    urgent = [
        {"title": t.title, "deadline": t.deadline.isoformat(), "priority": t.priority}
        for t in pending + in_progress
        if t.deadline and (t.deadline - now).total_seconds() < 3 * 86400
    ]

    return {
        "user": user,
        "pending": len(pending),
        "in_progress": len(in_progress),
        "done": len(done),
        "total": len(tasks),
        "urgent_deadlines": urgent,
        "completion_rate": f"{len(done)/len(tasks)*100:.0f}%" if tasks else "N/A",
    }


@router.post("/smart-replan")
def smart_replan(payload: dict, db: Session = Depends(get_db)):
    """
    Dependency-aware replanning after a schedule change.
    Input: {
        "user": "Pranav",
        "change_description": "Moved architecture walkthrough from Monday to Wednesday",
        "hours_per_day": 6
    }
    Output: Restructured plan that respects dependency chains and flags deadline risks.
    """
    user = payload.get("user", "").strip()
    change_desc = payload.get("change_description", "").strip()
    hours_per_day = payload.get("hours_per_day", 6)

    if not user:
        raise HTTPException(status_code=400, detail="user is required")
    if not change_desc:
        raise HTTPException(status_code=400, detail="change_description is required")

    # Get all pending tasks with dependencies
    tasks = (
        db.query(Task)
        .filter(Task.owner.ilike(f"%{user}%"), Task.status.notin_(["Done"]))
        .order_by(Task.priority_score.desc())
        .all()
    )

    if not tasks:
        return {"user": user, "plan": "No pending tasks to replan.", "risks": []}

    # Recalculate scores
    for t in tasks:
        t.priority_score = compute_priority_score(t)
    db.commit()
    tasks.sort(key=lambda t: t.priority_score, reverse=True)

    # Get blockers
    blockers = db.query(Blocker).filter(Blocker.is_resolved == False).limit(10).all()
    blocker_text = "\n".join(f"- [{b.severity}] {b.description}" for b in blockers) or "None"

    # Build task list with dependency info
    task_lines = []
    for t in tasks:
        dl = t.deadline.strftime("%Y-%m-%d %H:%M") if t.deadline else "no deadline"
        dep = f" | BLOCKED BY: {t.dependency}" if t.dependency else ""
        task_lines.append(
            f"- \"{t.title}\" | priority:{t.priority} | score:{t.priority_score:.2f} | "
            f"deadline:{dl} | status:{t.status}{dep}"
        )
    task_text = "\n".join(task_lines)

    # Get current calendar events if connected
    calendar_context = ""
    try:
        from backend.services import google_calendar as gcal
        if gcal.is_authenticated():
            events = gcal.list_events()
            if events:
                event_lines = [f"- {e['summary']} | {e['start']} → {e['end']}" for e in events[:10]]
                calendar_context = f"\n\nCURRENT CALENDAR EVENTS:\n" + "\n".join(event_lines)
    except Exception:
        pass

    system = f"""You are an intelligent schedule replanning AI for {user}.
Today is {datetime.utcnow().strftime('%A, %B %d, %Y')}.
Available: {hours_per_day} hours per day.

A SCHEDULE CHANGE has occurred:
>>> {change_desc} <<<

You must now RESTRUCTURE the entire plan considering:

1. **DEPENDENCY CHAINS**: If Task A blocks Task B, Task A MUST be scheduled before Task B. 
   - If Task A was moved later, Task B and everything downstream must also move.
   - Explicitly identify which tasks are now forced to shift.

2. **DEADLINE RISKS**: After restructuring, check if any deadlines are now impossible to meet.
   - Flag them clearly with ⚠️ DEADLINE AT RISK
   - Suggest mitigation (work overtime, delegate, request extension)

3. **PRIORITY PRESERVATION**: Keep the highest-priority items as early as possible.
   - If a blocker moved later, the blocked tasks can use the freed-up earlier slot for other work.

4. **CONFLICT DETECTION**: If the change creates overlapping meetings/tasks, resolve them.

FORMAT YOUR RESPONSE AS:

**📋 IMPACT ANALYSIS:**
- What changed and what's affected downstream

**⚠️ RISKS IDENTIFIED:**
- Any deadlines at risk, dependency violations, or conflicts

**📅 RESTRUCTURED PLAN:**
(Day-by-day time-blocked schedule)

**💡 RECOMMENDATIONS:**
- Suggestions to stay on track despite the change

Active blockers:
{blocker_text}
{calendar_context}"""

    user_prompt = f"""Here are my tasks:\n{task_text}\n\nThe change was: {change_desc}\n\nRestructure my plan."""

    plan = _ai._direct_chat(system, user_prompt)

    return {
        "user": user,
        "change": change_desc,
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "tasks_count": len(tasks),
        "restructured_plan": plan,
    }

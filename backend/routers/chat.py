"""
/chat — AI Chatbot Agent that can manage tasks conversationally.
Supports: assign tasks, mark done, flag, plan day, ask questions.
"""
import json
import traceback
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.followup import FollowUp
from backend.services.ai_processor import AIProcessor
from backend.services.scheduler import compute_priority_score
from backend.services.memory_service import MemoryService

router = APIRouter(prefix="/chat", tags=["Chatbot Agent"])
_ai = AIProcessor()
_memory = MemoryService()


def _get_task_context(db: Session, owner: str | None = None) -> str:
    """Build a context string of current tasks for the AI."""
    q = db.query(Task).filter(Task.status.notin_(["Done"]))
    if owner:
        q = q.filter(Task.owner.ilike(f"%{owner}%"))
    tasks = q.order_by(Task.priority_score.desc()).limit(20).all()

    if not tasks:
        return "No pending tasks found."

    lines = []
    for t in tasks:
        dl = t.deadline.strftime("%Y-%m-%d") if t.deadline else "no deadline"
        lines.append(
            f"- ID:{t.id} | \"{t.title}\" | owner:{t.owner or 'unassigned'} | "
            f"priority:{t.priority} | score:{t.priority_score:.2f} | "
            f"status:{t.status} | deadline:{dl}"
        )
    return "\n".join(lines)


def _get_blocker_context(db: Session) -> str:
    blockers = db.query(Blocker).filter(Blocker.is_resolved == False).limit(10).all()
    if not blockers:
        return "No active blockers."
    return "\n".join(f"- [{b.severity}] {b.description}" for b in blockers)


def _get_memory_context(db: Session, query: str) -> str:
    """Search semantic memory (pgvector) for relevant meeting history."""
    try:
        results = _memory.search_similar(db, query, top_k=3)
        if not results:
            return "No relevant meeting history found."
        lines = []
        for r in results:
            sim = r.get("similarity", 0)
            if sim < 0.3:  # skip very low relevance
                continue
            lines.append(
                f"- [{r.get('meeting_title', '?')} | {r.get('meeting_date', '?')[:10]}] "
                f"(relevance: {sim:.0%}): \"{r.get('chunk_text', '')[:200]}...\""
            )
        return "\n".join(lines) if lines else "No highly relevant meeting history found."
    except Exception:
        return "Memory search unavailable."


@router.post("/")
def chat_with_agent(payload: dict, db: Session = Depends(get_db)):
    """
    Conversational AI agent for task management.
    Input: {"message": "...", "user": "Pranav"}
    Output: {"reply": "...", "actions_taken": [...]}
    """
    message = payload.get("message", "").strip()
    user = payload.get("user", "").strip()

    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    # Build context for the AI
    task_context = _get_task_context(db, owner=user if user else None)
    blocker_context = _get_blocker_context(db)
    all_tasks_context = _get_task_context(db) if user else task_context
    memory_context = _get_memory_context(db, message)

    system_prompt = f"""You are an AI Task Assistant for {user or 'the team'}.
You help manage tasks, plan schedules, and coordinate work.
You have access to semantic memory of all past meeting transcripts and can recall historical context.

CURRENT TASKS FOR {user or 'EVERYONE'}:
{task_context}

ALL TEAM TASKS (top 20 by priority):
{all_tasks_context}

ACTIVE BLOCKERS:
{blocker_context}

RELEVANT MEETING HISTORY (from semantic memory search):
{memory_context}

TODAY'S DATE: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}

You can perform these ACTIONS by including them in your response as JSON commands:
- To mark a task done: {{"action": "mark_done", "task_id": "<uuid>"}}
- To assign a task: {{"action": "assign", "task_id": "<uuid>", "owner": "<name>"}}
- To change priority: {{"action": "set_priority", "task_id": "<uuid>", "priority": "Critical|High|Medium|Low"}}
- To flag/escalate: {{"action": "flag", "task_id": "<uuid>", "reason": "<why>"}}
- To create a new task: {{"action": "create_task", "title": "<title>", "owner": "<name>", "priority": "Medium", "deadline": "YYYY-MM-DD or null"}}
- To resolve a blocker: {{"action": "resolve_blocker", "description_contains": "<partial text>"}}

RULES:
1. Always be helpful and actionable
2. When user asks "plan my day" or "what should I work on", analyze their tasks by priority score and suggest a time-blocked schedule
3. When user says "mark X as done" or "I finished X", find the matching task and include the mark_done action
4. When user asks to assign/flag/create, include the appropriate action
5. Include action commands as ```json blocks at the END of your response
6. You can include multiple actions in one response
7. If you can't find a matching task, say so and list similar tasks
8. Give concise, direct answers. No fluff.
9. When user asks about past discussions, decisions, or meeting history, use the RELEVANT MEETING HISTORY context to provide accurate answers with sources
10. Reference meeting names and dates when citing historical context

Respond naturally, then include any action commands at the end."""

    try:
        reply = _ai._direct_chat(system_prompt, message)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

    # Parse and execute any actions from the response
    actions_taken = _execute_actions(reply, db, user)

    # Clean the reply (remove json blocks from display)
    clean_reply = _strip_action_blocks(reply)

    return {
        "reply": clean_reply,
        "actions_taken": actions_taken,
        "user": user,
    }


def _execute_actions(reply: str, db: Session, default_user: str) -> list[dict]:
    """Parse JSON action blocks from the AI reply and execute them."""
    import re
    actions_taken = []

    # Find all JSON blocks in the response
    json_blocks = re.findall(r'```json\s*(\{.*?\})\s*```', reply, re.DOTALL)
    # Also try inline JSON objects with "action" key
    inline_actions = re.findall(r'(\{"action".*?\})', reply)

    all_commands = json_blocks + inline_actions

    for block in all_commands:
        try:
            cmd = json.loads(block)
        except json.JSONDecodeError:
            continue

        action = cmd.get("action")
        if not action:
            continue

        try:
            if action == "mark_done":
                task = db.query(Task).filter(Task.id == cmd["task_id"]).first()
                if task:
                    task.status = "Done"
                    db.commit()
                    actions_taken.append({"action": "mark_done", "task": task.title, "success": True})

            elif action == "assign":
                task = db.query(Task).filter(Task.id == cmd["task_id"]).first()
                if task:
                    task.owner = cmd.get("owner", default_user)
                    db.commit()
                    actions_taken.append({"action": "assign", "task": task.title, "owner": task.owner, "success": True})

            elif action == "set_priority":
                task = db.query(Task).filter(Task.id == cmd["task_id"]).first()
                if task:
                    task.priority = cmd.get("priority", "Medium")
                    task.priority_score = compute_priority_score(task)
                    db.commit()
                    actions_taken.append({"action": "set_priority", "task": task.title, "priority": task.priority, "success": True})

            elif action == "flag":
                task = db.query(Task).filter(Task.id == cmd["task_id"]).first()
                if task:
                    task.priority = "Critical"
                    task.priority_score = 0.99
                    task.escalation_count += 1
                    db.commit()
                    # Create escalation follow-up
                    fu = FollowUp(
                        follow_up_type="escalation",
                        description=f"FLAGGED: {task.title} — {cmd.get('reason', 'flagged by user')}",
                        assignee=task.owner,
                        due_date=datetime.utcnow(),
                    )
                    db.add(fu)
                    db.commit()
                    actions_taken.append({"action": "flag", "task": task.title, "success": True})

            elif action == "create_task":
                from dateutil.parser import parse as dateparse
                deadline = None
                if cmd.get("deadline"):
                    try:
                        deadline = dateparse(cmd["deadline"])
                    except Exception:
                        pass
                new_task = Task(
                    title=cmd.get("title", "New Task"),
                    owner=cmd.get("owner", default_user),
                    priority=cmd.get("priority", "Medium"),
                    deadline=deadline,
                    status="Pending",
                    priority_score=0.5,
                )
                db.add(new_task)
                db.commit()
                # Compute proper score
                new_task.priority_score = compute_priority_score(new_task)
                db.commit()
                actions_taken.append({"action": "create_task", "task": new_task.title, "success": True})

            elif action == "resolve_blocker":
                desc_match = cmd.get("description_contains", "")
                blocker = db.query(Blocker).filter(
                    Blocker.is_resolved == False,
                    Blocker.description.ilike(f"%{desc_match}%")
                ).first()
                if blocker:
                    blocker.is_resolved = True
                    db.commit()
                    actions_taken.append({"action": "resolve_blocker", "blocker": blocker.description, "success": True})

        except Exception as e:
            actions_taken.append({"action": action, "error": str(e), "success": False})

    return actions_taken


def _strip_action_blocks(text: str) -> str:
    """Remove JSON action blocks from the display text."""
    import re
    # Remove ```json ... ``` blocks
    text = re.sub(r'```json\s*\{.*?\}\s*```', '', text, flags=re.DOTALL)
    # Remove trailing whitespace
    return text.strip()

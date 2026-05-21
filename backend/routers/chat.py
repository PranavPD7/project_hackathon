"""
/chat — AI Chatbot Agent with Agentic RAG pipeline.
Pipeline: query_enhancer → query_classifier → retrieve → retrieval_grader → (refine/generate)
Supports: assign tasks, mark done, flag, plan day, ask questions.
"""
import json
import traceback
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.followup import FollowUp
from backend.services.ai_processor import AIProcessor, _chat
from backend.services.scheduler import compute_priority_score
from backend.services.memory_service import MemoryService

router = APIRouter(prefix="/chat", tags=["Chatbot Agent"])
_ai = AIProcessor()
_memory = MemoryService()


# ═══════════════════════════════════════════════════════════════════════════════
# AGENTIC RAG PIPELINE NODES
# ═══════════════════════════════════════════════════════════════════════════════

def _query_enhance(message: str, history: list[dict]) -> str:
    """Node 1: Enhance/rewrite the user query for better semantic retrieval."""
    # Short messages or confirmations don't need enhancement
    if len(message.split()) <= 3:
        return message

    recent = ""
    for msg in history[-4:]:
        if msg.get("content"):
            recent += f"{msg['role']}: {msg['content'][:100]}\n"

    enhanced = _chat(
        system="You are a query rewriter. Given a user message and recent conversation context, "
               "rewrite the message into a clear, standalone search query optimized for semantic search "
               "over meeting transcripts and task databases. Keep it concise (1-2 sentences). "
               "If the message is already clear, return it as-is. Output ONLY the rewritten query, nothing else.",
        user=f"Recent conversation:\n{recent}\n\nUser message: {message}",
        temperature=0.0,
    )
    return enhanced.strip() or message


def _query_classify(message: str) -> str:
    """Node 2: Classify the query intent.
    Returns: 'greeting' | 'off_topic' | 'task_query'
    """
    classification = _chat(
        system="You are a query classifier for an AI task management assistant. "
               "Classify the user message into exactly ONE category:\n"
               "- 'greeting' — hi, hello, hey, good morning, how are you, etc.\n"
               "- 'off_topic' — questions unrelated to tasks, schedules, meetings, work management "
               "(e.g., weather, sports, cooking recipes, general knowledge)\n"
               "- 'task_query' — anything about tasks, schedules, meetings, planning, deadlines, "
               "blockers, team, work, status updates, marking done, assigning, replanning, "
               "or confirming a previously proposed plan (yes/go ahead/lock it in)\n\n"
               "Output ONLY the category name, nothing else.",
        user=message,
        temperature=0.0,
    )
    result = classification.strip().lower().strip("'\"")
    if result not in ("greeting", "off_topic", "task_query"):
        return "task_query"  # default to task_query for safety
    return result


def _retrieve(db: Session, query: str, top_k: int = 3) -> list[dict]:
    """Node 3: Retrieve relevant documents from semantic memory (pgvector)."""
    try:
        results = _memory.search_similar(db, query, top_k=top_k)
        return results or []
    except Exception:
        return []


def _grade_retrieval(query: str, docs: list[dict]) -> tuple[bool, list[dict]]:
    """Node 4: Grade retrieved documents for relevance. Returns (is_relevant, filtered_docs)."""
    if not docs:
        return False, []

    doc_summaries = "\n".join(
        f"Doc {i+1} (similarity={d.get('similarity', 0):.2f}): {d.get('chunk_text', '')[:200]}"
        for i, d in enumerate(docs)
    )

    grading = _chat(
        system="You are a retrieval grader. Given a query and retrieved documents, "
               "output a comma-separated list of document numbers that are RELEVANT to answering the query. "
               "A document is relevant if it contains information that helps answer the query. "
               "If NONE are relevant, output 'NONE'. Output ONLY the numbers or 'NONE', nothing else.",
        user=f"Query: {query}\n\nDocuments:\n{doc_summaries}",
        temperature=0.0,
    )

    result = grading.strip().upper()
    if result == "NONE":
        return False, []

    # Parse relevant doc indices
    relevant = []
    for part in result.replace(",", " ").split():
        try:
            idx = int(part) - 1
            if 0 <= idx < len(docs):
                relevant.append(docs[idx])
        except ValueError:
            continue

    return len(relevant) > 0, relevant


def _refine_query(original_query: str) -> str:
    """Node 5: Refine the query for a second retrieval attempt."""
    refined = _chat(
        system="You are a search query optimizer. The original query did not return relevant results "
               "from a meeting transcript database. Rewrite it using different keywords, synonyms, "
               "or broader terms to improve search results. Output ONLY the refined query.",
        user=f"Original query: {original_query}",
        temperature=0.1,
    )
    return refined.strip() or original_query


def _greeting_response(message: str, user: str) -> str:
    """Node: Handle greeting messages without full pipeline."""
    return _chat(
        system=f"You are a friendly AI task management assistant for {user}. "
               f"Respond to the greeting warmly and briefly. Mention that you can help with "
               f"planning schedules, managing tasks, checking meeting history, or answering questions. "
               f"Keep it to 1-2 sentences. Today is {datetime.now().strftime('%Y-%m-%d')}.",
        user=message,
        temperature=0.5,
    )


def _off_topic_response(message: str) -> str:
    """Node: Handle off-topic messages."""
    return _chat(
        system="You are an AI task management assistant. The user asked something unrelated to "
               "task management, scheduling, or work. Politely redirect them. "
               "Say something like: 'That's outside my expertise — I'm best at planning your schedule, "
               "managing tasks, and searching meeting history. How can I help with those?'",
        user=message,
        temperature=0.3,
    )


def _run_rag_pipeline(message: str, history: list[dict], db: Session) -> tuple[str, str, str]:
    """Run the full RAG pipeline. Returns (classification, enhanced_query, memory_context)."""

    # Node 1: Enhance query
    enhanced_query = _query_enhance(message, history)

    # Node 2: Classify
    classification = _query_classify(message)

    if classification in ("greeting", "off_topic"):
        return classification, enhanced_query, ""

    # Node 3: Retrieve
    docs = _retrieve(db, enhanced_query, top_k=3)

    # Node 4: Grade retrieval
    is_relevant, graded_docs = _grade_retrieval(enhanced_query, docs)

    # Node 5: If not relevant, refine query and retry ONCE
    if not is_relevant and docs:
        refined = _refine_query(enhanced_query)
        docs_retry = _retrieve(db, refined, top_k=3)
        is_relevant, graded_docs = _grade_retrieval(refined, docs_retry)

    # Build memory context from graded docs
    if graded_docs:
        lines = []
        for r in graded_docs:
            sim = r.get("similarity", 0)
            lines.append(
                f"- [{r.get('meeting_title', '?')} | {r.get('meeting_date', '?')[:10]}] "
                f"(relevance: {sim:.0%}): \"{r.get('chunk_text', '')[:200]}...\""
            )
        memory_context = "\n".join(lines)
    else:
        memory_context = "No relevant meeting history found."

    return classification, enhanced_query, memory_context


_COLLAB_KEYWORDS = {"walkthrough", "review", "sync", "demo", "handoff", "align", "sign-off", "check-in", "standup", "retro", "approval", "discuss"}


def _needs_meeting(title: str) -> bool:
    """Detect if a task title implies collaboration (needs a meeting, not a focus block)."""
    title_lower = title.lower()
    return any(kw in title_lower for kw in _COLLAB_KEYWORDS)


def _get_task_context(db: Session, owner: str | None = None) -> str:
    """Build a context string of current tasks for the AI (excludes past-deadline tasks)."""
    q = db.query(Task).filter(Task.status.notin_(["Done"]))
    if owner:
        q = q.filter(Task.owner.ilike(f"%{owner}%"))
    tasks = q.order_by(Task.priority_score.desc()).limit(25).all()

    if not tasks:
        return "No pending tasks found."

    today = datetime.now().date()

    # Fetch unresolved blockers for cross-referencing
    blocker_descs = [
        b.description.lower()
        for b in db.query(Blocker).filter(Blocker.is_resolved == False).all()
        if b.description
    ]

    lines = []
    for t in tasks:
        # Skip tasks whose deadline has already passed
        if t.deadline and t.deadline.date() < today:
            continue
        dl = t.deadline.strftime("%Y-%m-%d") if t.deadline else "no deadline"
        collab_tag = " | ⚠️ NEEDS_MEETING (collaborative)" if _needs_meeting(t.title) else ""

        # Detect if task is blocked by dependency or active blocker
        title_lower = t.title.lower()
        is_blocked = bool(t.dependency) or any(
            title_lower in bd or bd in title_lower for bd in blocker_descs
        )
        blocked_tag = f" | 🔒 BLOCKED (dep: {t.dependency})" if t.dependency else (
            " | 🔒 BLOCKED (active blocker)" if is_blocked else ""
        )

        lines.append(
            f"- ID:{t.id} | \"{t.title}\" | owner:{t.owner or 'unassigned'} | "
            f"priority:{t.priority} | score:{t.priority_score:.2f} | "
            f"status:{t.status} | deadline:{dl}{collab_tag}{blocked_tag}"
        )
    return "\n".join(lines) if lines else "No pending tasks with upcoming deadlines."


def _get_blocker_context(db: Session) -> str:
    blockers = db.query(Blocker).filter(Blocker.is_resolved == False).limit(10).all()
    if not blockers:
        return "No active blockers."
    return "\n".join(f"- [{b.severity}] {b.description}" for b in blockers)


def _get_memory_context(db: Session, query: str) -> str:
    """Search semantic memory (pgvector) for relevant meeting history."""
    try:
        results = _memory.search_similar(db, query, top_k=2)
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
    history = payload.get("history", [])  # conversation history from frontend

    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    # ── AGENTIC RAG PIPELINE ──────────────────────────────────────────────────
    classification, enhanced_query, memory_context = _run_rag_pipeline(message, history, db)

    # Fast-path for greetings and off-topic
    if classification == "greeting":
        reply = _greeting_response(message, user)
        return {"reply": reply, "actions_taken": [], "pipeline": {"classification": "greeting"}}
    if classification == "off_topic":
        reply = _off_topic_response(message)
        return {"reply": reply, "actions_taken": [], "pipeline": {"classification": "off_topic"}}

    # ── Full task_query path ──────────────────────────────────────────────────
    task_context = _get_task_context(db, owner=user if user else None)
    blocker_context = _get_blocker_context(db)
    all_tasks_context = _get_task_context(db) if user else task_context

    # Team directory for meeting scheduling
    from backend.services.team_directory import get_all_contacts, lookup_email
    contacts = get_all_contacts()
    contacts_text = "\n".join(f"- {name}: {email}" for name, email in contacts.items()) if contacts else "No contacts stored yet."

    # Current Google Calendar events
    calendar_context = "Google Calendar not connected."
    calendar_provider = "none"
    try:
        from backend.services import google_calendar as gcal
        if gcal.is_authenticated():
            calendar_provider = "google"
            events = gcal.list_events()
            if events:
                cal_lines = [f"- event_id:{e['event_id']} | \"{e['summary']}\" | {e['start']} → {e['end']} | meet:{e.get('meet_link', '')}" for e in events]
                calendar_context = "\n".join(cal_lines)
            else:
                calendar_context = "No upcoming events."
    except Exception:
        calendar_context = "Calendar unavailable."

    # Microsoft Teams / Outlook Calendar events (fallback or additional)
    teams_context = "Microsoft Teams not connected."
    try:
        from backend.services import ms_teams
        if ms_teams.is_authenticated():
            if calendar_provider == "none":
                calendar_provider = "teams"
            else:
                calendar_provider = "both"
            teams_events = ms_teams.list_events()
            if teams_events:
                teams_lines = [f"- event_id:{e['event_id']} | \"{e['summary']}\" | {e['start']} → {e['end']} | teams:{e.get('meet_link', '')}" for e in teams_events]
                teams_context = "\n".join(teams_lines)
            else:
                teams_context = "No upcoming Teams events."
    except Exception:
        teams_context = "Teams calendar unavailable."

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

TEAM DIRECTORY (known emails for scheduling meetings):
{contacts_text}

CURRENT GOOGLE CALENDAR EVENTS (next 7 days):
{calendar_context}

CURRENT MICROSOFT TEAMS/OUTLOOK EVENTS (next 7 days):
{teams_context}

CALENDAR PROVIDER: {calendar_provider} (use this to decide whether to create events on Google or Teams)

TODAY'S DATE: {datetime.now().strftime('%Y-%m-%d %H:%M')}

You can perform these ACTIONS by including them in your response as JSON commands:
- To mark a task done: {{"action": "mark_done", "task_id": "<uuid>"}}
- To assign a task: {{"action": "assign", "task_id": "<uuid>", "owner": "<name>"}}
- To change priority: {{"action": "set_priority", "task_id": "<uuid>", "priority": "Critical|High|Medium|Low"}}
- To flag/escalate: {{"action": "flag", "task_id": "<uuid>", "reason": "<why>"}}
- To create a new task: {{"action": "create_task", "title": "<title>", "owner": "<name>", "priority": "Medium", "deadline": "YYYY-MM-DD or null"}}
- To resolve a blocker: {{"action": "resolve_blocker", "description_contains": "<partial text>"}}
- To schedule a meeting: {{"action": "schedule_meeting", "title": "<title>", "date": "YYYY-MM-DD", "start_hour": 10, "duration_minutes": 60, "attendees": ["email@example.com"], "add_meet_link": true, "calendar": "google|teams"}}
- To cancel a meeting: {{"action": "cancel_meeting", "event_id": "<event_id>", "title": "<event title for fallback matching>", "calendar": "google|teams"}}
- To reschedule a meeting: {{"action": "reschedule_meeting", "event_id": "<event_id>", "new_date": "YYYY-MM-DD", "new_start_hour": 14, "calendar": "google|teams"}}
- To block focus time: {{"action": "focus_block", "task_title": "<what to work on>", "date": "YYYY-MM-DD", "start_hour": 9, "duration_minutes": 120, "calendar": "google|teams"}}
- To replan after a schedule change: {{"action": "smart_replan", "change_description": "<what changed and why>"}}
- To save a team member's email: {{"action": "add_contact", "name": "<full name>", "email": "<email@example.com>"}}

RULES:
1. Always be helpful and actionable
2. When user asks "plan my day" or "what should I work on", analyze their tasks by priority score and suggest a time-blocked schedule
3. When user says "mark X as done" or "I finished X", find the matching task and include the mark_done action
4. When user asks to assign/flag/create, include the appropriate action
5. Include action commands as SEPARATE ```json blocks at the END of your response. Each action gets its OWN fenced block. Example of CORRECT format with two actions:
   ```json
   {{"action": "focus_block", "task_title": "Task A", "date": "2026-05-19", "start_hour": 9, "duration_minutes": 120}}
   ```
   ```json
   {{"action": "focus_block", "task_title": "Task B", "date": "2026-05-19", "start_hour": 11, "duration_minutes": 60}}
   ```
   NEVER wrap multiple actions in a JSON array. Each action = one separate ```json block.
6. You can include multiple actions in one response — just use separate ```json blocks for each
7. If you can't find a matching task, say so and list similar tasks
8. Give concise, direct answers. No fluff.
9. When user asks about past discussions, decisions, or meeting history, use the RELEVANT MEETING HISTORY context to provide accurate answers with sources
10. Reference meeting names and dates when citing historical context
11. When user reschedules or moves a meeting/task, ALWAYS trigger smart_replan to restructure the entire schedule. Consider dependency chains — if Task A blocks Task B and A moves later, B must also move. Flag deadline risks.
12. MEETING vs FOCUS BLOCK — CHECK EVERY TASK INDIVIDUALLY:
   - FIRST check: Does the task have ⚠️ NEEDS_MEETING tag? If YES → MUST be schedule_meeting. Using focus_block for a NEEDS_MEETING task is a VIOLATION.
   - SECOND check: Does the title contain "review", "walkthrough", "sync", "demo", "check-in", "discuss", or mention another person? If YES → schedule_meeting.
   - ONLY remaining tasks → focus_block.
   - For schedule_meeting: look up attendee emails in TEAM DIRECTORY. Use MEETING HISTORY to identify who was involved. Add Google Meet link.
   - If attendee email is missing from directory, ASK the user for it.
13. For meetings: check the TEAM DIRECTORY for attendee emails. If the email is NOT in the directory, ASK the user for it. Once they provide it, save it with add_contact and then schedule the meeting.
14. When user provides an email for a team member, ALWAYS save it with add_contact so you remember it for future meetings.
15. NEVER say "give me a moment", "one moment", "let me process", "let me fix", "let me update the calendar", "I'll schedule these now", or ANY phrase that implies a future action. You have ONE response — there is no follow-up. If you need to create calendar events, the JSON action blocks MUST appear in THIS response or they will NEVER execute. Saying you will do something without including the ```json blocks is the same as doing nothing.
16. When user asks to "replan", "fix my schedule", "reschedule my week", or says they missed tasks/were on leave, IMMEDIATELY trigger smart_replan with a clear change_description. Then present a concrete day-by-day plan as TEXT ONLY (see rule 24).
17. NEVER schedule overlapping time blocks. Each focus_block or meeting must have a DIFFERENT time slot. Check start_hour + duration_minutes of each block — the next block must start AFTER the previous one ends. Do NOT schedule the same task twice.
18. Prefer scheduling during reasonable work hours but adapt to the user's preference. Space blocks out with breaks in between. Max 3-4 deep focus blocks per day is realistic.
19. NEVER schedule anything in the past. Today is {datetime.now().strftime('%Y-%m-%d')}. Only schedule from TODAY onwards.
20. Do NOT create duplicate tasks. If two tasks are essentially the same work (e.g., "Fix retry logic" and "Finalize retry mechanism"), pick ONE and schedule it once. Consolidate similar items.
21. Only schedule tasks that still have relevant deadlines. Tasks whose deadlines have already passed are excluded from context — do not try to schedule them.
22. SCHEDULING ORDER — STRICTLY follow the priority score. Higher score = schedule FIRST (earlier time slots, earlier days). The score already accounts for urgency, deadline proximity, business impact, and dependencies. A task with score 0.85 MUST be scheduled before a task with score 0.60.
23. BLOCKED TASKS — ABSOLUTE RULE, NO EXCEPTIONS:
   - Any task tagged 🔒 BLOCKED MUST be completely EXCLUDED from the schedule. Do NOT give it a time slot. Do NOT include it in the day-by-day plan. Pretend it does not exist for scheduling purposes.
   - After presenting the schedule, add a separate "⚠️ Blocked Tasks (excluded from schedule):" section listing each blocked task and its dependency.
   - For each blocked task, if YOU know how to resolve the blocker (e.g., you can schedule a meeting with the person who owns the dependency), SUGGEST the fix and ask the user: "I can schedule a meeting with [person] to unblock [task]. Want me to include that?"
   - Only if the user agrees should you regenerate the plan with that task included.
   - If you don't know how to fix the blocker, just list it and move on.
24. SCHEDULE PLANNING — TWO-STEP CONFIRMATION FLOW (CRITICAL):
   When user asks for a multi-day schedule, plan, or "plan my week/days":
   Step 1: Present the schedule as a clean TEXT-ONLY day-by-day plan. NO ```json action blocks. The plan must ONLY contain non-blocked tasks.
   IMPORTANT: For each task in the plan, label it as either [Focus Block] or [Meeting] based on rule 12. Any task tagged ⚠️ NEEDS_MEETING MUST show as [Meeting]. If attendee emails are missing, ask for them.
   End with: "Would you like me to lock this into your calendar, or do you want any changes?"
   Step 2: When user confirms (says "yes", "go ahead", "lock it in", "looks good", "do it", etc.):
   - Start IMMEDIATELY with the ```json blocks. No preamble like "Locking in your schedule" or "Here are the entries". Just the blocks.
   - One ```json block per calendar item. If the plan had 10 items, output exactly 10 blocks.
   - After all blocks, write ONLY: "Done! All locked in."
   - CRITICAL: Do NOT waste output on re-explaining the plan or narration. Every token matters.
   If user requests changes, adjust and present updated TEXT plan for another confirmation.
   This rule does NOT apply to single ad-hoc requests like "schedule a meeting with X" — those execute immediately per rule 15.25. CALENDAR SELECTION — Every calendar action (schedule_meeting, focus_block, cancel_meeting, reschedule_meeting) MUST include a "calendar" field set to "google" or "teams".
   - If the user explicitly says "Teams", "Outlook", "Microsoft" → use "teams".
   - If the user explicitly says "Google", "GCal" → use "google".
   - If the user does not specify, ASK which calendar they want. Do NOT default silently.
Respond naturally, then include any action commands at the end."""

    try:
        # Build conversation messages with history (last 10 turns to avoid token overflow)
        conv_history = []
        for msg in history[-10:]:
            role = msg.get("role")
            content = msg.get("content", "")
            if role in ("user", "assistant") and content:
                conv_history.append({"role": role, "content": content})
        # Add the current message
        conv_history.append({"role": "user", "content": message})
        reply = _ai._direct_chat_with_history(system_prompt, conv_history)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

    # Parse and execute any actions from the response
    actions_taken = _execute_actions(reply, db, user)

    # Send email briefing if schedule was created/updated
    _maybe_send_briefing(actions_taken, db, user)

    # Clean the reply (remove json blocks from display)
    clean_reply = _strip_action_blocks(reply)

    return {
        "reply": clean_reply,
        "actions_taken": actions_taken,
        "user": user,
        "pipeline": {
            "classification": classification,
            "enhanced_query": enhanced_query,
            "retrieval_used": memory_context != "No relevant meeting history found.",
        },
    }


def _get_calendar_service(preference: str = None):
    """Return the active calendar service module (Google or Teams), or None.
    If preference is 'teams' or 'google', try that first."""
    google_svc, teams_svc = None, None
    try:
        from backend.services import google_calendar as gcal
        if gcal.is_authenticated():
            google_svc = gcal
    except Exception:
        pass
    try:
        from backend.services import ms_teams
        if ms_teams.is_authenticated():
            teams_svc = ms_teams
    except Exception:
        pass

    pref = (preference or "").lower().strip()
    if pref in ("teams", "microsoft", "outlook", "ms"):
        if teams_svc:
            return teams_svc, "teams"
        if google_svc:
            return google_svc, "google"
    elif pref in ("google", "gcal"):
        if google_svc:
            return google_svc, "google"
        if teams_svc:
            return teams_svc, "teams"
    else:
        # Default: try Google first for backward compat
        if google_svc:
            return google_svc, "google"
        if teams_svc:
            return teams_svc, "teams"
    return None, "none"


def _execute_actions(reply: str, db: Session, default_user: str) -> list[dict]:
    """Parse JSON action blocks from the AI reply and execute them."""
    import re
    actions_taken = []
    _cache = {"events": None}  # mutable cache for calendar events across loop iterations

    # Find all JSON blocks in the response (individual objects)
    json_blocks = re.findall(r'```json\s*(\{.*?\})\s*```', reply, re.DOTALL)
    # Also find JSON arrays inside code fences
    json_arrays = re.findall(r'```json\s*(\[.*?\])\s*```', reply, re.DOTALL)
    # Also try inline JSON objects with "action" key
    inline_actions = re.findall(r'(\{"action".*?\})', reply)
    # Also try bare JSON arrays (not in code fences)
    bare_arrays = re.findall(r'(?<!`)\[(\s*\{"action".*?)\]', reply, re.DOTALL)

    all_commands = []
    # Parse individual blocks
    for block in json_blocks + inline_actions:
        try:
            obj = json.loads(block)
            if isinstance(obj, dict):
                all_commands.append(obj)
        except json.JSONDecodeError:
            continue
    # Parse arrays (from code fences or bare)
    for arr_str in json_arrays:
        try:
            arr = json.loads(arr_str)
            if isinstance(arr, list):
                all_commands.extend([item for item in arr if isinstance(item, dict)])
        except json.JSONDecodeError:
            continue
    for arr_str in bare_arrays:
        try:
            arr = json.loads('[' + arr_str + ']')
            if isinstance(arr, list):
                all_commands.extend([item for item in arr if isinstance(item, dict)])
        except json.JSONDecodeError:
            continue

    for cmd in all_commands:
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

            elif action == "schedule_meeting":
                cal_svc, cal_type = _get_calendar_service(cmd.get("calendar"))
                if cal_svc:
                    from dateutil.parser import parse as dateparse
                    meeting_date = dateparse(cmd.get("date", datetime.now().strftime("%Y-%m-%d")))
                    start_hour = int(cmd.get("start_hour", 10))
                    duration = int(cmd.get("duration_minutes", 60))
                    start_time = meeting_date.replace(hour=start_hour, minute=0, second=0)
                    end_time = start_time + timedelta(minutes=duration)

                    # Duplicate & conflict check
                    if _cache["events"] is None:
                        _cache["events"] = cal_svc.list_events() or []
                    title_lower = cmd.get("title", "").lower().strip()
                    duplicate = False
                    conflict = False
                    for ev in _cache["events"]:
                        ev_start = dateparse(ev["start"]).replace(tzinfo=None)
                        ev_end = dateparse(ev["end"]).replace(tzinfo=None)
                        # Exact duplicate: same title + overlapping time
                        if title_lower and title_lower in ev.get("summary", "").lower() and start_time < ev_end and end_time > ev_start:
                            duplicate = True
                            break
                        # Time conflict
                        if start_time < ev_end and end_time > ev_start:
                            conflict = True

                    if duplicate:
                        actions_taken.append({
                            "action": "schedule_meeting",
                            "error": f"Duplicate: '{cmd.get('title')}' already exists at this time",
                            "success": False,
                        })
                        continue

                    if conflict:
                        actions_taken.append({
                            "action": "schedule_meeting",
                            "error": f"Time conflict: {start_time.strftime('%H:%M')}-{end_time.strftime('%H:%M')} overlaps with existing event",
                            "success": False,
                        })
                        continue

                    result = cal_svc.create_event(
                        summary=cmd.get("title", "Meeting"),
                        start_time=start_time,
                        end_time=end_time,
                        attendees=cmd.get("attendees"),
                        add_meet_link=cmd.get("add_meet_link", True),
                    )
                    actions_taken.append({
                        "action": "schedule_meeting",
                        "title": cmd.get("title"),
                        "meet_link": result.get("meet_link", ""),
                        "html_link": result.get("html_link", ""),
                        "provider": cal_type,
                        "success": True,
                    })
                    # Add to cache so subsequent meetings in same batch detect conflicts
                    _cache["events"].append({
                        "start": start_time.isoformat(),
                        "end": end_time.isoformat(),
                        "summary": cmd.get("title", "Meeting"),
                    })
                else:
                    actions_taken.append({"action": "schedule_meeting", "error": "No calendar connected (Google or Teams)", "success": False})

            elif action == "cancel_meeting":
                cal_svc, cal_type = _get_calendar_service(cmd.get("calendar"))
                if cal_svc:
                    event_id = cmd.get("event_id", "")
                    if not event_id or len(event_id) < 10:
                        # AI probably fabricated an ID — try to find by title match
                        target_title = cmd.get("title", "").lower().strip()
                        if target_title:
                            found_events = cal_svc.list_events() or []
                            match = next(
                                (e for e in found_events if target_title in e.get("summary", "").lower()),
                                None,
                            )
                            if match:
                                event_id = match["event_id"]
                        if not event_id or len(event_id) < 10:
                            actions_taken.append({"action": "cancel_meeting", "error": f"Could not find event to cancel (title: {cmd.get('title', 'unknown')})", "success": False})
                            continue
                    try:
                        cal_svc.delete_event(event_id)
                        actions_taken.append({"action": "cancel_meeting", "event_id": event_id[:30] + "...", "success": True})
                    except Exception as del_err:
                        actions_taken.append({"action": "cancel_meeting", "error": str(del_err), "success": False})
                else:
                    actions_taken.append({"action": "cancel_meeting", "error": "No calendar connected", "success": False})

            elif action == "reschedule_meeting":
                cal_svc, cal_type = _get_calendar_service(cmd.get("calendar"))
                if cal_svc:
                    from dateutil.parser import parse as dateparse
                    new_date = dateparse(cmd.get("new_date"))
                    new_hour = int(cmd.get("new_start_hour", 10))
                    new_start = new_date.replace(hour=new_hour, minute=0, second=0)
                    result = cal_svc.update_event(
                        event_id=cmd.get("event_id"),
                        start_time=new_start,
                        end_time=new_start + timedelta(hours=1),
                    )
                    actions_taken.append({
                        "action": "reschedule_meeting",
                        "event_id": cmd.get("event_id"),
                        "new_time": new_start.isoformat(),
                        "success": True,
                    })
                else:
                    actions_taken.append({"action": "reschedule_meeting", "error": "No calendar connected", "success": False})

            elif action == "focus_block":
                cal_svc, cal_type = _get_calendar_service(cmd.get("calendar"))
                if cal_svc:
                    from dateutil.parser import parse as dateparse
                    block_date = dateparse(cmd.get("date", datetime.now().strftime("%Y-%m-%d")))
                    start_hour = int(cmd.get("start_hour", 9))
                    duration = int(cmd.get("duration_minutes", 120))

                    # Guard: reject past dates
                    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                    if block_date.replace(hour=0, minute=0, second=0, microsecond=0) < today:
                        actions_taken.append({"action": "focus_block", "error": f"Cannot schedule in the past ({block_date.strftime('%Y-%m-%d')})", "success": False})
                        continue

                    start_time = block_date.replace(hour=start_hour, minute=0, second=0)
                    end_time = start_time + timedelta(minutes=duration)

                    # Conflict check using cached events (fetch once, reuse)
                    if _cache["events"] is None:
                        _cache["events"] = cal_svc.list_events() or []
                    conflict = False
                    for ev in _cache["events"]:
                        ev_start = dateparse(ev["start"]).replace(tzinfo=None)
                        ev_end = dateparse(ev["end"]).replace(tzinfo=None)
                        if start_time < ev_end and end_time > ev_start:
                            conflict = True
                            break

                    if conflict:
                        actions_taken.append({
                            "action": "focus_block",
                            "error": f"Time conflict: {start_time.strftime('%H:%M')}-{end_time.strftime('%H:%M')} overlaps with existing event",
                            "success": False,
                        })
                    else:
                        result = cal_svc.create_focus_block(
                            task_title=cmd.get("task_title", "Focus Time"),
                            start_time=start_time,
                            duration_minutes=duration,
                        )
                        actions_taken.append({
                            "action": "focus_block",
                            "title": result.get("summary"),
                            "html_link": result.get("html_link", ""),
                            "provider": cal_type,
                            "success": True,
                        })
                        # Add to cache so subsequent blocks in same batch detect conflicts
                        _cache["events"].append({
                            "start": start_time.isoformat(),
                            "end": end_time.isoformat(),
                            "summary": cmd.get("task_title", "Focus Time"),
                        })
                else:
                    actions_taken.append({"action": "focus_block", "error": "No calendar connected (Google or Teams)", "success": False})

            elif action == "smart_replan":
                change_desc = cmd.get("change_description", "Schedule change")
                # Call the smart replan endpoint logic directly
                from backend.routers.planner import smart_replan as _do_replan
                replan_result = _do_replan(
                    {"user": default_user, "change_description": change_desc, "hours_per_day": 6},
                    db,
                )
                actions_taken.append({
                    "action": "smart_replan",
                    "restructured_plan": replan_result.get("restructured_plan", ""),
                    "success": True,
                })

            elif action == "add_contact":
                from backend.services.team_directory import add_contact
                name = cmd.get("name", "")
                email = cmd.get("email", "")
                if name and email:
                    add_contact(name, email)
                    actions_taken.append({
                        "action": "add_contact",
                        "name": name,
                        "email": email,
                        "success": True,
                    })

        except Exception as e:
            actions_taken.append({"action": action, "error": str(e), "success": False})

    return actions_taken


def _maybe_send_briefing(actions_taken: list[dict], db: Session, user: str):
    """Send email briefing whenever the user's schedule changes."""
    _SCHEDULE_ACTIONS = {"focus_block", "schedule_meeting", "cancel_meeting", "reschedule_meeting"}
    schedule_changed = any(
        a.get("success") and a.get("action") in _SCHEDULE_ACTIONS
        for a in actions_taken
    )
    is_replan = any(
        a.get("success") and a.get("action") == "smart_replan"
        for a in actions_taken
    )

    if not schedule_changed and not is_replan:
        return

    try:
        from backend.services.reminder_service import send_schedule_briefing
        from backend.services.team_directory import lookup_email
        email = lookup_email(user)
        if email:
            result = send_schedule_briefing(email, db, is_replan=is_replan)
            if result.get("success"):
                actions_taken.append({"action": "email_briefing", "sent_to": email, "success": True})
    except Exception as e:
        actions_taken.append({"action": "email_briefing", "error": str(e), "success": False})


def _strip_action_blocks(text: str) -> str:
    """Remove JSON action blocks from the display text."""
    import re
    # Remove ```json ... ``` blocks (objects and arrays)
    text = re.sub(r'```json\s*[\{\[].*?[\}\]]\s*```', '', text, flags=re.DOTALL)
    # Remove trailing whitespace
    return text.strip()

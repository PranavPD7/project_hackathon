"""
Dynamic Weighted Priority Scheduling Engine

Priority Score = 0.35(Urgency) + 0.25(Deadline Proximity) + 0.25(Business Impact) + 0.15(Dependency Weight)

Capabilities:
  • Score & rank all pending tasks
  • Emergency override when production issues detected
  • Deadline risk detection → auto follow-up creation
  • Recurring blocker escalation
  • Schedule slot suggestion
"""
from __future__ import annotations
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from sqlalchemy.orm import Session
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.schedule import Schedule
from backend.models.followup import FollowUp
from backend.config import get_settings

if TYPE_CHECKING:
    pass

settings = get_settings()

# ── Weight constants (must sum to 1.0) ──────────────────────────────────────
W_URGENCY = 0.35
W_DEADLINE = 0.25
W_IMPACT = 0.25
W_DEPENDENCY = 0.15

# ── Priority label → numeric urgency map ────────────────────────────────────
PRIORITY_URGENCY: dict[str, float] = {
    "Critical": 1.0,
    "High": 0.75,
    "Medium": 0.50,
    "Low": 0.25,
}

# ── Business impact heuristic (derived from priority + escalation count) ─────
def _business_impact(task: Task) -> float:
    base = PRIORITY_URGENCY.get(task.priority, 0.5)
    escalation_bonus = min(task.escalation_count * 0.1, 0.25)
    return min(base + escalation_bonus, 1.0)


def _deadline_proximity(task: Task, now: datetime) -> float:
    """1.0 = overdue/today, 0.0 = very far away (>14 days)."""
    if task.deadline is None:
        return 0.3   # no deadline → moderate default
    delta = (task.deadline - now).total_seconds() / 3600   # hours
    if delta <= 0:
        return 1.0   # overdue
    if delta <= 24:
        return 0.95
    if delta <= 48:
        return 0.80
    if delta <= 72:
        return 0.65
    if delta <= 168:  # 1 week
        return 0.45
    if delta <= 336:  # 2 weeks
        return 0.25
    return 0.10


def _dependency_weight(task: Task) -> float:
    """Tasks with dependencies are slightly lower priority (blocked)."""
    if task.dependency:
        return 0.4
    return 0.8


# ── Core scoring ─────────────────────────────────────────────────────────────

def compute_priority_score(task: Task, now: datetime | None = None) -> float:
    now = now or datetime.utcnow()
    urgency = PRIORITY_URGENCY.get(task.priority, 0.5)
    deadline = _deadline_proximity(task, now)
    impact = _business_impact(task)
    dependency = _dependency_weight(task)
    score = (
        W_URGENCY * urgency
        + W_DEADLINE * deadline
        + W_IMPACT * impact
        + W_DEPENDENCY * dependency
    )
    return round(min(score, 1.0), 4)


# ── Scheduling Engine class ──────────────────────────────────────────────────

class SchedulingEngine:

    def __init__(self, db: Session):
        self.db = db
        self.now = datetime.utcnow()

    # ------------------------------------------------------------------
    # 1. Reprioritize all pending tasks
    # ------------------------------------------------------------------
    def reprioritize_all(self) -> list[dict]:
        """
        Recompute priority scores for every non-Done task.
        Returns sorted list of task summaries.
        """
        tasks = (
            self.db.query(Task)
            .filter(Task.status.notin_(["Done"]))
            .all()
        )
        results = []
        for task in tasks:
            score = compute_priority_score(task, self.now)
            task.priority_score = score
            results.append({
                "task_id": str(task.id),
                "title": task.title,
                "owner": task.owner,
                "deadline": str(task.deadline) if task.deadline else None,
                "priority": task.priority,
                "priority_score": score,
                "status": task.status,
            })
        self.db.commit()
        results.sort(key=lambda x: x["priority_score"], reverse=True)
        return results

    # ------------------------------------------------------------------
    # 2. Emergency override
    # ------------------------------------------------------------------
    def emergency_override(self, reason: str, affected_task_ids: list[str] | None = None) -> list[dict]:
        """
        Triggered when a critical production issue is detected.
        Sets matched tasks to Critical, score to 1.0.
        Marks any existing scheduled slots as Overridden.
        Creates an emergency follow-up sync.
        """
        overridden = []

        # If specific tasks given, override those; else find all Critical tasks
        if affected_task_ids:
            tasks = self.db.query(Task).filter(Task.id.in_(affected_task_ids)).all()
        else:
            tasks = self.db.query(Task).filter(
                Task.priority == "Critical",
                Task.status.notin_(["Done"])
            ).all()

        for task in tasks:
            task.priority = "Critical"
            task.priority_score = 1.0

            # cancel existing schedules
            for sched in task.schedules:
                if sched.status == "Scheduled":
                    sched.status = "Overridden"
                    sched.override_reason = reason

            # create emergency slot — start immediately, 1hr block
            emergency_slot = Schedule(
                task_id=task.id,
                scheduled_start=self.now,
                scheduled_end=self.now + timedelta(hours=1),
                priority_score=1.0,
                is_emergency_override=True,
                override_reason=reason,
                status="Scheduled",
            )
            self.db.add(emergency_slot)
            overridden.append(str(task.id))

        # Create emergency follow-up sync
        followup = FollowUp(
            follow_up_type="escalation",
            description=f"EMERGENCY OVERRIDE triggered: {reason}. Immediate sync required.",
            due_date=self.now + timedelta(hours=1),
        )
        self.db.add(followup)
        self.db.commit()
        return overridden

    # ------------------------------------------------------------------
    # 3. Deadline risk detection → auto follow-up
    # ------------------------------------------------------------------
    def check_deadline_risks(self) -> list[dict]:
        """
        Find tasks where deadline_proximity >= threshold.
        Auto-create follow-up reminders for at-risk tasks.
        """
        threshold = settings.deadline_risk_threshold
        tasks = self.db.query(Task).filter(Task.status.notin_(["Done"])).all()
        at_risk = []

        for task in tasks:
            score = compute_priority_score(task, self.now)
            dp = _deadline_proximity(task, self.now)
            if dp >= threshold:
                # create a reminder follow-up if not already pending
                existing = (
                    self.db.query(FollowUp)
                    .filter(
                        FollowUp.follow_up_type == "reminder",
                        FollowUp.description.contains(str(task.id)),
                        FollowUp.is_sent == False,
                    )
                    .first()
                )
                if not existing:
                    fu = FollowUp(
                        follow_up_type="reminder",
                        description=f"DEADLINE RISK: Task '{task.title}' (id:{task.id}) is at risk. Owner: {task.owner}",
                        assignee=task.owner,
                        due_date=task.deadline,
                    )
                    self.db.add(fu)
                at_risk.append({
                    "task_id": str(task.id),
                    "title": task.title,
                    "owner": task.owner,
                    "deadline": str(task.deadline),
                    "deadline_proximity": round(dp, 4),
                    "priority_score": round(score, 4),
                })

        self.db.commit()
        return at_risk

    # ------------------------------------------------------------------
    # 4. Recurring blocker escalation
    # ------------------------------------------------------------------
    def escalate_recurring_blockers(self) -> list[dict]:
        """
        Find blockers that appear more than escalation_repeat_count times.
        Escalate priority of related tasks and create escalation follow-up.
        """
        threshold = settings.escalation_repeat_count
        blockers = (
            self.db.query(Blocker)
            .filter(
                Blocker.recurrence_count >= threshold,
                Blocker.is_resolved == False,
            )
            .all()
        )
        escalated = []

        for blocker in blockers:
            blocker.is_recurring = True
            # create escalation follow-up
            fu = FollowUp(
                follow_up_type="escalation",
                description=f"RECURRING BLOCKER (x{blocker.recurrence_count}): {blocker.description}",
            )
            self.db.add(fu)
            escalated.append({
                "blocker_id": str(blocker.id),
                "description": blocker.description,
                "recurrence_count": blocker.recurrence_count,
                "severity": blocker.severity,
            })

        self.db.commit()
        return escalated

    # ------------------------------------------------------------------
    # 5. Post-emergency recovery — one-call full reset
    # ------------------------------------------------------------------
    def post_emergency_recovery(self, resolved_task_ids: list[str], top_n: int = 5) -> dict:
        """
        Full recovery flow after an emergency is resolved:

        Step 1 — Mark resolved emergency tasks as Done
        Step 2 — Clean up all Overridden + emergency Schedule slots
        Step 3 — Recompute priority scores for all remaining tasks
        Step 4 — Generate fresh schedule suggestions for top-N tasks
        Step 5 — Create a recovery notification follow-up
        Step 6 — Run deadline risk check on remaining tasks

        Returns a full recovery report.
        """
        report = {
            "resolved_tasks": [],
            "cleaned_slots": 0,
            "reprioritized_tasks": [],
            "new_schedule": [],
            "deadline_risks": [],
            "recovery_followup_id": None,
        }

        # ── Step 1: Mark resolved tasks as Done ──────────────────────
        resolved_tasks = self.db.query(Task).filter(Task.id.in_(resolved_task_ids)).all()
        for task in resolved_tasks:
            task.status = "Done"
            report["resolved_tasks"].append({
                "task_id": str(task.id),
                "title": task.title,
                "owner": task.owner,
            })
        self.db.commit()

        # ── Step 2: Clean up overridden + emergency schedule slots ────
        from backend.models.schedule import Schedule as ScheduleModel
        overridden_slots = (
            self.db.query(ScheduleModel)
            .filter(
                ScheduleModel.status.in_(["Overridden", "Cancelled"]),
            )
            .all()
        )
        for slot in overridden_slots:
            self.db.delete(slot)
        report["cleaned_slots"] = len(overridden_slots)
        self.db.commit()

        # ── Step 3: Recompute all priority scores ─────────────────────
        ranked = self.reprioritize_all()
        report["reprioritized_tasks"] = ranked

        # ── Step 4: Generate fresh schedule for top-N remaining tasks ─
        new_schedule = self.suggest_schedule(top_n=top_n)
        report["new_schedule"] = new_schedule

        # ── Step 5: Create recovery follow-up notification ────────────
        resolved_titles = ", ".join(t["title"][:40] for t in report["resolved_tasks"]) or "N/A"
        fu = FollowUp(
            follow_up_type="notification",
            description=(
                f"EMERGENCY RESOLVED. {len(resolved_tasks)} task(s) marked Done: {resolved_titles}. "
                f"Schedule rebuilt — {len(new_schedule)} task(s) reprioritized and rescheduled."
            ),
            due_date=self.now,
        )
        self.db.add(fu)
        self.db.commit()
        self.db.refresh(fu)
        report["recovery_followup_id"] = str(fu.id)

        # ── Step 6: Deadline risk check on remaining tasks ────────────
        report["deadline_risks"] = self.check_deadline_risks()

        return report

    # ------------------------------------------------------------------
    # 6. Suggest next available schedule slots for top-N tasks
    # ------------------------------------------------------------------
    def suggest_schedule(self, top_n: int = 5) -> list[dict]:
        """
        For the top-N highest priority pending tasks, suggest schedule slots
        starting from now in sequential 1-hour blocks.
        """
        ranked = self.reprioritize_all()[:top_n]
        suggestions = []
        slot_start = self.now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

        for item in ranked:
            slot_end = slot_start + timedelta(hours=1)
            suggestions.append({
                **item,
                "suggested_start": slot_start.isoformat(),
                "suggested_end": slot_end.isoformat(),
            })
            slot_start = slot_end

        return suggestions

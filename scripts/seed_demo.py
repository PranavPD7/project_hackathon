"""
scripts/seed_demo.py — Seed a demo meeting so you can see the dashboard working
without filling in Azure keys first.

This seeds directly into PostgreSQL (bypasses AI) using dummy data.

Usage:
    python scripts/seed_demo.py
"""
import sys, os, uuid
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import SessionLocal, Base, engine
from backend.models.meeting import Meeting
from backend.models.task import Task
from backend.models.blocker import Blocker
from backend.models.followup import FollowUp

# Import all models so tables exist
from backend.models.schedule import Schedule
from backend.models.embedding import TranscriptEmbedding

Base.metadata.create_all(bind=engine)

DEMO_TRANSCRIPT = """
Sudeep: We need to fix the deployment issue by Friday. The production instability
is continuing because of the staging mismatch.

John: I agree, this is blocking the release pipeline. I'll look into the config diff.

Manager: This is critical. Can we get an ETA? We're losing user sessions hourly.

Sudeep: I'll have a patch ready by Thursday EOD. John can validate on staging Friday morning.

Mahika: There's also a database migration pending from last sprint. It's been blocked
by the infra team not updating the credentials.

Manager: That's been mentioned before. Why is this still open? Let's escalate.

John: I'll follow up with infra today. The migration needs to go in before Friday
or it'll block the next sprint entirely.

Sudeep: Agreed. Also the monitoring alerts on the payment service are still noisy.
We should reduce the threshold or it'll page everyone over the weekend.

Manager: Let's schedule a quick 30-min sync Thursday to review all of this.
"""

def seed():
    db = SessionLocal()
    try:
        meeting = Meeting(
            id=uuid.uuid4(),
            title="Sprint Review & Production Incident Sync",
            source="manual",
            organizer="Manager",
            transcript_raw=DEMO_TRANSCRIPT,
            summary=(
                "Meeting focused on critical production instability caused by a staging/prod config mismatch. "
                "Pranav owns the deployment fix (due Friday). John owns the DB migration escalation. "
                "A follow-up sync is scheduled for Thursday. Risk level: High."
            ),
            risk_level="High",
            risk_score=0.82,
            meeting_date=datetime.utcnow() - timedelta(hours=2),
        )
        db.add(meeting)
        db.flush()

        tasks = [
            Task(meeting_id=meeting.id, title="Fix deployment pipeline config mismatch",
                 owner="Sudeep", deadline=datetime.utcnow() + timedelta(days=2),
                 deadline_raw="Friday", priority="Critical", priority_score=0.95, status="In Progress"),
            Task(meeting_id=meeting.id, title="Validate staging environment post-patch",
                 owner="John", deadline=datetime.utcnow() + timedelta(days=3),
                 deadline_raw="Friday morning", priority="High", priority_score=0.78, status="Pending"),
            Task(meeting_id=meeting.id, title="Escalate DB migration credentials to infra team",
                 owner="John", deadline=datetime.utcnow() + timedelta(days=1),
                 deadline_raw="Today", priority="High", priority_score=0.82, status="Pending",
                 dependency="Infra team credentials update"),
            Task(meeting_id=meeting.id, title="Run pending database migration",
                 owner="John", deadline=datetime.utcnow() + timedelta(days=3),
                 deadline_raw="Before Friday", priority="High", priority_score=0.75, status="Blocked",
                 dependency="Infra team credentials"),
            Task(meeting_id=meeting.id, title="Reduce payment service monitoring alert threshold",
                 owner="Sudeep", deadline=datetime.utcnow() + timedelta(days=3),
                 deadline_raw="Before weekend", priority="Medium", priority_score=0.52, status="Pending"),
            Task(meeting_id=meeting.id, title="Schedule Thursday 30-min review sync",
                 owner="Manager", deadline=datetime.utcnow() + timedelta(days=1),
                 deadline_raw="Thursday", priority="Medium", priority_score=0.48, status="Pending"),
        ]

        blockers = [
            Blocker(meeting_id=meeting.id, description="Staging and production config mismatch causing deployment failures",
                    severity="Critical", is_recurring=True, recurrence_count=3),
            Blocker(meeting_id=meeting.id, description="Infra team has not updated database migration credentials",
                    severity="High", recurrence_count=2),
            Blocker(meeting_id=meeting.id, description="Payment service monitoring alerts are too noisy — false positives",
                    severity="Medium", recurrence_count=1),
        ]

        followups = [
            FollowUp(meeting_id=meeting.id, follow_up_type="escalation",
                     description="RECURRING BLOCKER: Staging/prod mismatch has occurred 3 times. Immediate architecture review needed.",
                     assignee="Manager", due_date=datetime.utcnow() + timedelta(hours=4)),
            FollowUp(meeting_id=meeting.id, follow_up_type="sync",
                     description="Thursday 30-min review sync: deployment status, DB migration, monitoring thresholds.",
                     assignee="Manager", due_date=datetime.utcnow() + timedelta(days=1)),
            FollowUp(meeting_id=meeting.id, follow_up_type="reminder",
                     description="DEADLINE RISK: DB migration must complete before Friday sprint cutoff. Escalate if blocked.",
                     assignee="John", due_date=datetime.utcnow() + timedelta(days=2)),
        ]

        for obj in tasks + blockers + followups:
            db.add(obj)

        db.commit()
        print("✅ Demo data seeded successfully!")
        print(f"   Meeting ID: {meeting.id}")
        print(f"   Tasks: {len(tasks)}")
        print(f"   Blockers: {len(blockers)}")
        print(f"   Follow-ups: {len(followups)}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()

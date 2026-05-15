"""
Test scenarios for the AI Workflow Orchestration Platform.
Run: python scripts/test_scenarios.py
"""
import requests
import json
import sys

BASE = "http://localhost:8000"

def post(path, body):
    r = requests.post(f"{BASE}{path}", json=body)
    return r.status_code, r.json() if r.status_code < 500 else r.text

def get(path):
    r = requests.get(f"{BASE}{path}")
    return r.status_code, r.json() if r.status_code < 500 else r.text

def header(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

# ── SCENARIO 1: High-urgency sprint crisis meeting ──────────────────────

header("SCENARIO 1: Sprint Crisis — Production Outage")
s1_status, s1 = post("/meetings/ingest", {
    "title": "Emergency Standup — Production Down",
    "transcript": """
    DevOps Lead: Production is down since 6 AM. The payment gateway is returning 503 errors.
    Backend Engineer: I traced it to the Redis cluster — node 3 crashed and failover didn't trigger.
    DevOps Lead: We need to restart the Redis cluster manually. Can you handle that in the next 30 minutes?
    Backend Engineer: Yes, I'll do it now. But we also need to fix the failover config so this doesn't repeat.
    Product Manager: How many customers are affected?
    Backend Engineer: About 2,000 transactions are stuck. We'll need to replay them after recovery.
    Product Manager: This is P0. I'll escalate to VP Engineering. We need a postmortem by end of day.
    DevOps Lead: Agreed. I'll also set up PagerDuty alerts for Redis health checks.
    QA Lead: Should we hold the release planned for today?
    Product Manager: Yes, freeze all deployments until production is stable.
    """,
    "source": "manual",
    "organizer": "Product Manager",
    "meeting_date": "2026-05-15T06:30:00"
})
print(f"Status: {s1_status}")
if s1_status == 201:
    print(f"Summary: {s1['summary'][:200]}...")
    print(f"Risk: {s1['risk_level']} (score: {s1['risk_score']})")
    print(f"Tasks: {s1['task_count']}, Blockers: {s1['blocker_count']}")

# ── SCENARIO 2: Calm planning meeting with multiple workstreams ─────────

header("SCENARIO 2: Quarterly Planning — Multiple Workstreams")
s2_status, s2 = post("/meetings/ingest", {
    "title": "Q3 Planning Kickoff",
    "transcript": """
    VP Engineering: Let's outline Q3 priorities. We have three main workstreams.
    Frontend Lead: Workstream 1 is the dashboard redesign. We need to migrate from React class components to hooks. Estimated 6 weeks. I'll own this with my team.
    Backend Lead: Workstream 2 is API v2. We're moving to GraphQL. Timeline is 8 weeks. Dependencies include the new auth service from the platform team.
    Platform Lead: The auth service will be ready by June 30. No blockers on our end.
    Data Lead: Workstream 3 is the analytics pipeline. We need to switch from batch processing to streaming. I'll need two additional engineers.
    VP Engineering: Hiring is frozen until July. Can you start with your current team and we'll reassess?
    Data Lead: We can start the architecture work but the implementation will be delayed without more people.
    VP Engineering: Fair enough. Let's set a checkpoint meeting for June 15 to review progress on all three workstreams.
    Frontend Lead: One more thing — we need updated design specs from the UX team by May 25.
    VP Engineering: I'll follow up with the UX director today.
    """,
    "source": "manual",
    "organizer": "VP Engineering",
    "meeting_date": "2026-05-15T10:00:00"
})
print(f"Status: {s2_status}")
if s2_status == 201:
    print(f"Summary: {s2['summary'][:200]}...")
    print(f"Risk: {s2['risk_level']} (score: {s2['risk_score']})")
    print(f"Tasks: {s2['task_count']}, Blockers: {s2['blocker_count']}")

# ── SCENARIO 3: Client-facing project with compliance concerns ──────────

header("SCENARIO 3: Client Delivery — Compliance Review")
s3_status, s3 = post("/meetings/ingest", {
    "title": "Acme Corp Integration — Weekly Sync",
    "transcript": """
    Project Manager: Let's review the Acme Corp integration status. Go-live is June 1.
    Security Engineer: I completed the penetration test. Found two critical vulnerabilities in the API — SQL injection on the search endpoint and missing rate limiting. These must be fixed before launch.
    Backend Developer: I can fix the SQL injection by tomorrow using parameterized queries. Rate limiting will take 2-3 days with Redis.
    Compliance Officer: We also need SOC 2 audit documentation. The auditor needs it by May 28. I've completed 60% of it.
    Project Manager: Can you finish the remaining 40% by May 25 so we have buffer time?
    Compliance Officer: That's tight but doable if I get the infrastructure diagrams from DevOps.
    DevOps Engineer: I'll send those by end of day today.
    Project Manager: What about the data migration? Client has 5 million records to import.
    Data Engineer: Migration script is ready. I tested with 1 million records — takes about 4 hours. We should schedule it for the weekend before go-live.
    Project Manager: Perfect. Let's do a dry run this Saturday with their staging data.
    """,
    "source": "manual",
    "organizer": "Project Manager",
    "meeting_date": "2026-05-15T14:00:00"
})
print(f"Status: {s3_status}")
if s3_status == 201:
    print(f"Summary: {s3['summary'][:200]}...")
    print(f"Risk: {s3['risk_level']} (score: {s3['risk_score']})")
    print(f"Tasks: {s3['task_count']}, Blockers: {s3['blocker_count']}")

# ── SCENARIO 4: Retrospective with recurring issues ─────────────────────

header("SCENARIO 4: Sprint Retrospective — Recurring Problems")
s4_status, s4 = post("/meetings/ingest", {
    "title": "Sprint 14 Retrospective",
    "transcript": """
    Scrum Master: What went well this sprint?
    Developer A: We shipped the notification system on time. Good collaboration between frontend and backend.
    Developer B: The new CI pipeline reduced build times from 20 minutes to 8 minutes.
    Scrum Master: What didn't go well?
    Developer A: Again, we had environment issues. Staging was down for two days because of Docker memory limits. This is the third sprint in a row.
    Developer B: Code reviews are still a bottleneck. PRs sit for 3-4 days before anyone looks at them.
    QA Engineer: Test coverage dropped from 82% to 74%. We keep skipping tests to meet deadlines.
    Scrum Master: These are recurring themes. What actions should we take?
    Developer A: We need to increase Docker memory limits on staging and set up monitoring alerts. I'll create a ticket.
    Developer B: Let's implement a 24-hour SLA for code reviews. If not reviewed in 24 hours, it auto-assigns to the tech lead.
    QA Engineer: I propose we block merges if test coverage drops below 80%. We can add a CI check for this.
    Scrum Master: All agreed. I'll track these as action items. Developer A owns the Docker fix by next Monday. Developer B will set up the review SLA bot by Wednesday. QA Engineer will add the coverage gate by Friday.
    """,
    "source": "manual",
    "organizer": "Scrum Master",
    "meeting_date": "2026-05-15T16:00:00"
})
print(f"Status: {s4_status}")
if s4_status == 201:
    print(f"Summary: {s4['summary'][:200]}...")
    print(f"Risk: {s4['risk_level']} (score: {s4['risk_score']})")
    print(f"Tasks: {s4['task_count']}, Blockers: {s4['blocker_count']}")

# ── NOW TEST OTHER ENDPOINTS ────────────────────────────────────────────

header("API: List all meetings")
code, meetings = get("/meetings/")
print(f"Status: {code}, Total meetings: {len(meetings)}")
for m in meetings:
    print(f"  • [{m['risk_level']}] {m['title']} — {m['task_count']} tasks, {m['blocker_count']} blockers")

header("API: List all tasks")
code, tasks = get("/tasks/")
print(f"Status: {code}, Total tasks: {len(tasks)}")
for t in tasks[:10]:
    print(f"  • [{t.get('priority','?')}] {t.get('title','?')} — owner: {t.get('owner','?')}")

header("API: List all blockers")
code, blockers = get("/blockers/")
print(f"Status: {code}, Total blockers: {len(blockers)}")
for b in blockers[:10]:
    print(f"  • [{b.get('severity','?')}] {b.get('description','?')[:80]}")

header("API: Scheduler — Reprioritize all tasks")
code, result = post("/scheduler/reprioritize", {})
print(f"Status: {code}")
if isinstance(result, dict):
    print(json.dumps(result, indent=2)[:500])

header("API: Memory — Semantic search")
code, result = post("/memory/search", {"query": "deployment issues and blockers", "top_k": 3})
print(f"Status: {code}")
if isinstance(result, list):
    for r in result:
        print(f"  • similarity={r.get('similarity',0):.3f}: {r.get('chunk_text','')[:100]}...")

header("API: List follow-ups")
code, followups = get("/followups/")
print(f"Status: {code}, Total follow-ups: {len(followups)}")
for f in followups[:8]:
    print(f"  • [{f.get('follow_up_type','?')}] {f.get('description','')[:80]}")

print(f"\n{'='*70}")
print("  ALL TESTS COMPLETE")
print(f"{'='*70}")

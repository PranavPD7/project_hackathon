"""
Demo Transcript Loader
Ingests all 5 demo meeting transcripts into the app via the /meetings/ingest API.
Run this ONCE to populate the database for demo purposes.

Usage:
    python demo/load_transcripts.py
"""
import requests
import sys
from pathlib import Path

API_BASE = "http://localhost:8000"

MEETINGS = [
    {
        "title": "Sprint Planning - Project Aurora - Week 14",
        "file": "meeting_1_sprint_planning.txt",
        "organizer": "Sarah Chen",
        "meeting_date": "2026-05-05T10:00:00",
    },
    {
        "title": "Technical Design Review - Microservices Migration Phase 2",
        "file": "meeting_2_technical_design.txt",
        "organizer": "Ravi Mehta",
        "meeting_date": "2026-05-08T14:00:00",
    },
    {
        "title": "Daily Standup - Project Aurora - May 12",
        "file": "meeting_3_daily_standup.txt",
        "organizer": "Sarah Chen",
        "meeting_date": "2026-05-12T09:15:00",
    },
    {
        "title": "Client Sync - Aurora Payment Platform Demo Preparation",
        "file": "meeting_4_client_sync.txt",
        "organizer": "Tom Wilson",
        "meeting_date": "2026-05-14T15:00:00",
    },
    {
        "title": "Risk Escalation - Sprint 14 Mid-Sprint Review",
        "file": "meeting_5_risk_escalation.txt",
        "organizer": "Maria Santos",
        "meeting_date": "2026-05-15T16:30:00",
    },
]


def load_transcripts():
    transcript_dir = Path(__file__).parent / "transcripts"
    
    print("=" * 60)
    print("  DEMO TRANSCRIPT LOADER")
    print("  Loading 5 meeting transcripts into the workflow app")
    print("=" * 60)
    print()

    success = 0
    failed = 0

    for i, meeting in enumerate(MEETINGS, 1):
        filepath = transcript_dir / meeting["file"]
        if not filepath.exists():
            print(f"  [{i}/5] ERROR: File not found: {filepath}")
            failed += 1
            continue

        transcript = filepath.read_text(encoding="utf-8")

        payload = {
            "title": meeting["title"],
            "transcript": transcript,
            "source": "manual",
            "organizer": meeting["organizer"],
            "meeting_date": meeting["meeting_date"],
        }

        print(f"  [{i}/5] Ingesting: {meeting['title']}")
        try:
            resp = requests.post(
                f"{API_BASE}/meetings/ingest",
                json=payload,
                timeout=120,
            )
            if resp.status_code == 200:
                data = resp.json()
                print(f"        Tasks extracted: {data.get('tasks_created', '?')}")
                print(f"        Blockers found:  {data.get('blockers_found', '?')}")
                print(f"        Risk level:      {data.get('risk_level', '?')}")
                print()
                success += 1
            else:
                print(f"        FAILED: {resp.status_code} - {resp.text[:200]}")
                print()
                failed += 1
        except requests.exceptions.ConnectionError:
            print(f"        ERROR: Cannot connect to {API_BASE}")
            print(f"        Make sure the backend is running: uvicorn backend.main:app")
            sys.exit(1)
        except Exception as e:
            print(f"        ERROR: {e}")
            failed += 1

    print("=" * 60)
    print(f"  DONE: {success} succeeded, {failed} failed")
    print("=" * 60)
    
    if success == 5:
        print()
        print("  All transcripts loaded! Now login as 'Pranav' in User mode")
        print("  to see the 'return from leave' experience.")
        print()
        print("  Try asking the AI chatbot:")
        print("    - 'What did I miss while I was on leave?'")
        print("    - 'What are my highest priority tasks?'")
        print("    - 'Are there any blockers I need to handle?'")
        print("    - 'What's happening with the client demo?'")
        print("    - 'Help me plan my first day back'")


if __name__ == "__main__":
    load_transcripts()

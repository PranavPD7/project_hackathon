"""
/calendar — Google Calendar + Meet integration endpoints.
Create, update, delete events and handle OAuth callback.
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.services import google_calendar as gcal

router = APIRouter(prefix="/calendar", tags=["Google Calendar"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class EventCreate(BaseModel):
    summary: str
    start_time: datetime
    end_time: datetime
    description: str = ""
    attendees: list[str] = []
    add_meet_link: bool = True


class EventUpdate(BaseModel):
    event_id: str
    summary: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    description: Optional[str] = None


class FocusBlockCreate(BaseModel):
    task_title: str
    start_time: datetime
    duration_minutes: int = 60


# ── OAuth ─────────────────────────────────────────────────────────────────────

@router.get("/auth-url")
def get_auth_url():
    """Get the Google OAuth2 authorization URL for calendar access."""
    url = gcal.get_auth_url()
    return {"auth_url": url}


@router.get("/callback")
def oauth_callback(code: str = Query(...)):
    """Exchange OAuth code for tokens."""
    try:
        token_data = gcal.exchange_code(code)
        return {"status": "connected", "has_refresh_token": bool(token_data.get("refresh_token"))}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth failed: {e}")


@router.get("/status")
def calendar_status():
    """Check if Google Calendar is connected."""
    return {"connected": gcal.is_authenticated()}


# ── Events CRUD ───────────────────────────────────────────────────────────────

@router.post("/events")
def create_event(payload: EventCreate):
    """Create a calendar event with optional Google Meet link."""
    if not gcal.is_authenticated():
        raise HTTPException(status_code=401, detail="Google Calendar not connected. Please authenticate first.")
    try:
        result = gcal.create_event(
            summary=payload.summary,
            start_time=payload.start_time,
            end_time=payload.end_time,
            description=payload.description,
            attendees=payload.attendees or None,
            add_meet_link=payload.add_meet_link,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/events")
def update_event(payload: EventUpdate):
    """Update/reschedule an existing calendar event."""
    if not gcal.is_authenticated():
        raise HTTPException(status_code=401, detail="Google Calendar not connected.")
    try:
        result = gcal.update_event(
            event_id=payload.event_id,
            summary=payload.summary,
            start_time=payload.start_time,
            end_time=payload.end_time,
            description=payload.description,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/events/{event_id}")
def delete_event(event_id: str):
    """Cancel/delete a calendar event."""
    if not gcal.is_authenticated():
        raise HTTPException(status_code=401, detail="Google Calendar not connected.")
    try:
        gcal.delete_event(event_id)
        return {"status": "deleted", "event_id": event_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/events")
def list_events(days: int = 7):
    """List upcoming calendar events for the next N days."""
    if not gcal.is_authenticated():
        raise HTTPException(status_code=401, detail="Google Calendar not connected.")
    try:
        events = gcal.list_events()
        return {"events": events, "count": len(events)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/focus-block")
def create_focus_block(payload: FocusBlockCreate):
    """Create a focus time block on the calendar (no Meet link)."""
    if not gcal.is_authenticated():
        raise HTTPException(status_code=401, detail="Google Calendar not connected.")
    try:
        result = gcal.create_focus_block(
            task_title=payload.task_title,
            start_time=payload.start_time,
            duration_minutes=payload.duration_minutes,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

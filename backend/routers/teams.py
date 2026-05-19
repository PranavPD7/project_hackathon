"""
/teams — Microsoft Teams + Outlook Calendar integration endpoints.
Create, update, delete events and handle OAuth callback.
Mirrors /calendar (Google) endpoints for consistency.
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.services import ms_teams

router = APIRouter(prefix="/teams", tags=["Microsoft Teams"])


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


class EventRespond(BaseModel):
    event_id: str
    action: str  # accept | decline | tentative
    comment: str = ""


# ── OAuth ─────────────────────────────────────────────────────────────────────

@router.get("/auth-url")
def get_auth_url():
    """Get the Microsoft OAuth2 authorization URL."""
    url = ms_teams.get_auth_url()
    return {"auth_url": url}


@router.get("/callback")
def oauth_callback(code: str = Query(...)):
    """Exchange OAuth code for tokens."""
    try:
        token_data = ms_teams.exchange_code(code)
        return {
            "status": "connected",
            "has_refresh_token": bool(token_data.get("refresh_token")),
            "profile": token_data.get("profile", {}),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth failed: {e}")


@router.get("/status")
def teams_status():
    """Check if Microsoft Teams is connected."""
    connected = ms_teams.is_authenticated()
    profile = ms_teams.get_profile() if connected else {}
    return {"connected": connected, "profile": profile}


# ── Events CRUD ───────────────────────────────────────────────────────────────

@router.post("/events")
def create_event(payload: EventCreate):
    """Create an Outlook Calendar event with optional Teams meeting link."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected. Please authenticate first.")
    try:
        result = ms_teams.create_event(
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


@router.patch("/events")
def update_event(payload: EventUpdate):
    """Update an Outlook Calendar event."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected.")
    try:
        result = ms_teams.update_event(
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
    """Delete an Outlook Calendar event."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected.")
    try:
        ms_teams.delete_event(event_id)
        return {"deleted": True, "event_id": event_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/events")
def list_events(days: int = 7):
    """List upcoming Outlook Calendar events."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected.")
    try:
        events = ms_teams.list_events()
        return {"events": events, "count": len(events)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/focus-block")
def create_focus_block(payload: FocusBlockCreate):
    """Create a focus time block on Outlook Calendar."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected.")
    try:
        result = ms_teams.create_focus_block(
            task_title=payload.task_title,
            start_time=payload.start_time,
            duration_minutes=payload.duration_minutes,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/events/respond")
def respond_to_event(payload: EventRespond):
    """Accept, decline, or tentatively accept an event."""
    if not ms_teams.is_authenticated():
        raise HTTPException(status_code=401, detail="Microsoft not connected.")
    try:
        result = ms_teams.respond_to_event(
            event_id=payload.event_id,
            action=payload.action,
            comment=payload.comment,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

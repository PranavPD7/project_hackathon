"""
/graph — Microsoft Teams / Graph API integration endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.schemas import GraphIngestRequest
from backend.services.graph_client import GraphClient
from backend.routers.meetings import ingest_meeting
from backend.schemas import MeetingIngest

router = APIRouter(prefix="/graph", tags=["Microsoft Graph"])
_graph = GraphClient()


@router.get("/meetings/{user_id}")
def list_teams_meetings(user_id: str):
    """List online meetings for a Teams user."""
    try:
        meetings = _graph.list_online_meetings(user_id)
        return {"user_id": user_id, "meetings": meetings, "count": len(meetings)}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Graph API error: {str(e)}")


@router.post("/ingest-from-teams")
def ingest_from_teams(payload: GraphIngestRequest, db: Session = Depends(get_db)):
    """
    Pull transcript from Teams via Graph API and run full AI pipeline.
    Falls back with error if transcript unavailable.
    """
    try:
        transcript = _graph.get_meeting_transcript(payload.user_id, payload.meeting_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Graph API error: {str(e)}")

    if not transcript:
        raise HTTPException(
            status_code=404,
            detail="Transcript not available for this meeting. Use manual upload instead.",
        )

    ingest_payload = MeetingIngest(
        title=payload.meeting_title,
        transcript=transcript,
        source="teams",
        teams_meeting_id=payload.meeting_id,
    )
    return ingest_meeting(ingest_payload, db)


@router.get("/calendar/{user_id}")
def get_calendar(user_id: str, top: int = 20):
    """Fetch upcoming calendar events for a user."""
    try:
        events = _graph.get_calendar_events(user_id, top=top)
        return {"user_id": user_id, "events": events, "count": len(events)}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Graph API error: {str(e)}")

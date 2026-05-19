"""
Google Calendar + Meet integration service.
Handles OAuth2 flow and calendar event CRUD (create, update, delete).
"""
import os
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

# Token storage path
_TOKEN_PATH = Path(__file__).parent.parent.parent / ".google_token.json"

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.send",
]

CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8501/")


def _get_client_config() -> dict:
    return {
        "web": {
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [REDIRECT_URI],
        }
    }


# Path to store PKCE code verifier between auth URL and token exchange
_VERIFIER_PATH = Path(__file__).parent.parent.parent / ".google_verifier.json"


def get_auth_url() -> str:
    """Generate the Google OAuth2 authorization URL."""
    flow = Flow.from_client_config(_get_client_config(), scopes=SCOPES)
    flow.redirect_uri = REDIRECT_URI
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    # Store the code_verifier for use during token exchange
    _VERIFIER_PATH.write_text(json.dumps({
        "code_verifier": flow.code_verifier,
        "state": state,
    }))
    return auth_url


def exchange_code(code: str) -> dict:
    """Exchange authorization code for tokens and save them."""
    flow = Flow.from_client_config(_get_client_config(), scopes=SCOPES)
    flow.redirect_uri = REDIRECT_URI
    # Restore the code_verifier from the auth URL step
    if _VERIFIER_PATH.exists():
        verifier_data = json.loads(_VERIFIER_PATH.read_text())
        flow.code_verifier = verifier_data.get("code_verifier")
    flow.fetch_token(code=code)
    creds = flow.credentials
    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": creds.scopes,
    }
    _TOKEN_PATH.write_text(json.dumps(token_data))
    return token_data


def get_credentials() -> Optional[Credentials]:
    """Load saved credentials from disk."""
    if not _TOKEN_PATH.exists():
        return None
    token_data = json.loads(_TOKEN_PATH.read_text())
    creds = Credentials(
        token=token_data["token"],
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=token_data.get("client_id", CLIENT_ID),
        client_secret=token_data.get("client_secret", CLIENT_SECRET),
        scopes=token_data.get("scopes"),
    )
    return creds


def is_authenticated() -> bool:
    """Check if we have valid stored credentials."""
    return _TOKEN_PATH.exists()


def _get_service():
    """Build the Google Calendar API service."""
    creds = get_credentials()
    if not creds:
        raise RuntimeError("Not authenticated with Google. Please connect your account first.")
    return build("calendar", "v3", credentials=creds)


def create_event(
    summary: str,
    start_time: datetime,
    end_time: datetime,
    description: str = "",
    attendees: list[str] = None,
    add_meet_link: bool = True,
) -> dict:
    """
    Create a Google Calendar event with optional Google Meet link.
    
    Args:
        summary: Event title
        start_time: Start datetime
        end_time: End datetime
        description: Event description
        attendees: List of email addresses to invite
        add_meet_link: Whether to generate a Google Meet link
    
    Returns:
        Created event data including htmlLink and meet link
    """
    service = _get_service()

    event_body = {
        "summary": summary,
        "description": description,
        "start": {
            "dateTime": start_time.isoformat(),
            "timeZone": "Asia/Kolkata",
        },
        "end": {
            "dateTime": end_time.isoformat(),
            "timeZone": "Asia/Kolkata",
        },
    }

    if attendees:
        event_body["attendees"] = [{"email": email} for email in attendees]

    if add_meet_link:
        event_body["conferenceData"] = {
            "createRequest": {
                "requestId": f"meet-{int(start_time.timestamp())}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }

    event = service.events().insert(
        calendarId="primary",
        body=event_body,
        conferenceDataVersion=1 if add_meet_link else 0,
        sendUpdates="all" if attendees else "none",
    ).execute()

    return {
        "event_id": event["id"],
        "summary": event.get("summary"),
        "start": event["start"].get("dateTime"),
        "end": event["end"].get("dateTime"),
        "html_link": event.get("htmlLink"),
        "meet_link": event.get("hangoutLink", ""),
    }


def update_event(
    event_id: str,
    summary: str = None,
    start_time: datetime = None,
    end_time: datetime = None,
    description: str = None,
) -> dict:
    """Update an existing calendar event (reschedule/rename)."""
    service = _get_service()

    # Get existing event
    event = service.events().get(calendarId="primary", eventId=event_id).execute()

    if summary:
        event["summary"] = summary
    if description:
        event["description"] = description
    if start_time:
        event["start"] = {"dateTime": start_time.isoformat(), "timeZone": "Asia/Kolkata"}
    if end_time:
        event["end"] = {"dateTime": end_time.isoformat(), "timeZone": "Asia/Kolkata"}

    updated = service.events().update(
        calendarId="primary",
        eventId=event_id,
        body=event,
        sendUpdates="all",
    ).execute()

    return {
        "event_id": updated["id"],
        "summary": updated.get("summary"),
        "start": updated["start"].get("dateTime"),
        "end": updated["end"].get("dateTime"),
        "html_link": updated.get("htmlLink"),
        "meet_link": updated.get("hangoutLink", ""),
    }


def delete_event(event_id: str) -> bool:
    """Delete/cancel a calendar event."""
    service = _get_service()
    service.events().delete(
        calendarId="primary",
        eventId=event_id,
        sendUpdates="all",
    ).execute()
    return True


def list_events(
    time_min: datetime = None,
    time_max: datetime = None,
    max_results: int = 20,
) -> list[dict]:
    """List upcoming calendar events."""
    service = _get_service()

    if not time_min:
        time_min = datetime.utcnow()
    if not time_max:
        time_max = time_min + timedelta(days=7)

    events_result = service.events().list(
        calendarId="primary",
        timeMin=time_min.isoformat() + "Z",
        timeMax=time_max.isoformat() + "Z",
        maxResults=max_results,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    events = events_result.get("items", [])
    return [
        {
            "event_id": e["id"],
            "summary": e.get("summary", "(No title)"),
            "start": e["start"].get("dateTime", e["start"].get("date")),
            "end": e["end"].get("dateTime", e["end"].get("date")),
            "meet_link": e.get("hangoutLink", ""),
        }
        for e in events
    ]


def create_focus_block(
    task_title: str,
    start_time: datetime,
    duration_minutes: int = 60,
) -> dict:
    """Create a focus time block (no attendees, no Meet link)."""
    end_time = start_time + timedelta(minutes=duration_minutes)
    return create_event(
        summary=f"Focus: {task_title}",
        start_time=start_time,
        end_time=end_time,
        description=f"Blocked time for: {task_title}",
        attendees=None,
        add_meet_link=False,
    )

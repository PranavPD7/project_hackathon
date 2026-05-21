"""
Microsoft Teams + Outlook Calendar integration service.
Handles OAuth2 flow and calendar event CRUD via Microsoft Graph API.
Mirrors the google_calendar.py interface for seamless swapping.
"""
import os
import json
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import requests

# Token storage path
_TOKEN_PATH = Path(__file__).parent.parent.parent / ".ms_token.json"

_GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# MS Graph timezone → UTC offset map (common ones)
_TZ_OFFSETS = {
    "Asia/Kolkata": "+05:30", "India Standard Time": "+05:30",
    "UTC": "+00:00", "Pacific Standard Time": "-08:00",
    "Eastern Standard Time": "-05:00",
}

def _fix_ms_datetime(dt_obj: dict) -> str:
    """Append timezone offset to MS Graph dateTime so JS parses correctly."""
    raw = dt_obj.get("dateTime", "")
    tz = dt_obj.get("timeZone", "")
    # Strip trailing fractional zeros
    if "." in raw:
        raw = raw.rstrip("0").rstrip(".")
    offset = _TZ_OFFSETS.get(tz, "+05:30")  # default IST
    if "+" not in raw and "-" not in raw[10:]:
        raw += offset
    return raw
_SCOPES = "openid profile email offline_access User.Read Calendars.Read Calendars.ReadWrite OnlineMeetings.ReadWrite"

# Read env
TENANT_ID = os.getenv("MS_TENANT_ID", "")
CLIENT_ID = os.getenv("MS_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("MS_CLIENT_SECRET", "")
REDIRECT_URI = os.getenv("MS_REDIRECT_URI", "http://localhost:8501/")

_PROXY = {}
_https_proxy = os.getenv("HTTPS_PROXY", "")
if _https_proxy:
    _PROXY = {"https": _https_proxy, "http": os.getenv("HTTP_PROXY", _https_proxy)}


def _authority_tenant() -> str:
    return "common"


def _token_url() -> str:
    return f"https://login.microsoftonline.com/{_authority_tenant()}/oauth2/v2.0/token"


def _authorize_url() -> str:
    return f"https://login.microsoftonline.com/{_authority_tenant()}/oauth2/v2.0/authorize"


# ── OAuth2 Flow ──────────────────────────────────────────────────────────────

def get_auth_url() -> str:
    """Generate the Microsoft OAuth2 authorization URL."""
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "response_mode": "query",
        "scope": _SCOPES,
        "state": secrets.token_urlsafe(12),
    }
    req = requests.Request("GET", _authorize_url(), params=params).prepare()
    return req.url


def exchange_code(code: str) -> dict:
    """Exchange authorization code for tokens and save them."""
    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "grant_type": "authorization_code",
        "scope": _SCOPES,
    }
    resp = requests.post(
        _token_url(),
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Token exchange failed: {resp.text}")

    token_data = resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Token exchange did not return access_token")

    # Fetch user profile
    me_resp = requests.get(
        f"{_GRAPH_BASE}/me?$select=id,displayName,mail,userPrincipalName",
        headers={"Authorization": f"Bearer {access_token}"},
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    profile = me_resp.json() if me_resp.ok else {}

    saved = {
        "access_token": access_token,
        "refresh_token": token_data.get("refresh_token"),
        "expires_at": int(time.time()) + int(token_data.get("expires_in", 3600)) - 60,
        "profile": profile,
    }
    _TOKEN_PATH.write_text(json.dumps(saved))
    return saved


def _load_token() -> Optional[dict]:
    """Load saved token from disk."""
    if not _TOKEN_PATH.exists():
        return None
    return json.loads(_TOKEN_PATH.read_text())


def _refresh_access_token(token_data: dict) -> dict:
    """Refresh the access token using the refresh token."""
    refresh_token = token_data.get("refresh_token")
    if not refresh_token:
        raise RuntimeError("No refresh token. Please reconnect Microsoft account.")

    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "scope": _SCOPES,
    }
    resp = requests.post(
        _token_url(),
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Token refresh failed: {resp.text}")

    new_data = resp.json()
    token_data["access_token"] = new_data.get("access_token")
    token_data["refresh_token"] = new_data.get("refresh_token") or token_data["refresh_token"]
    token_data["expires_at"] = int(time.time()) + int(new_data.get("expires_in", 3600)) - 60
    _TOKEN_PATH.write_text(json.dumps(token_data))
    return token_data


def _get_access_token() -> str:
    """Get a valid access token, refreshing if expired."""
    token_data = _load_token()
    if not token_data:
        raise RuntimeError("Not authenticated with Microsoft. Please connect your account first.")

    if int(time.time()) >= int(token_data.get("expires_at", 0)):
        token_data = _refresh_access_token(token_data)

    return token_data["access_token"]


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {_get_access_token()}",
        "Content-Type": "application/json",
    }


def is_authenticated() -> bool:
    """Check if we have valid stored credentials."""
    return _TOKEN_PATH.exists()


def get_profile() -> dict:
    """Get the stored user profile."""
    token_data = _load_token()
    if not token_data:
        return {}
    return token_data.get("profile", {})


# ── Calendar CRUD (mirrors google_calendar.py interface) ─────────────────────

def create_event(
    summary: str,
    start_time: datetime,
    end_time: datetime,
    description: str = "",
    attendees: list[str] = None,
    add_meet_link: bool = True,
) -> dict:
    """Create an Outlook Calendar event with optional Teams meeting link."""
    event_body = {
        "subject": summary,
        "body": {
            "contentType": "text",
            "content": description,
        },
        "start": {
            "dateTime": start_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "timeZone": "Asia/Kolkata",
        },
        "end": {
            "dateTime": end_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "timeZone": "Asia/Kolkata",
        },
    }

    if attendees:
        event_body["attendees"] = [
            {"emailAddress": {"address": email}, "type": "required"}
            for email in attendees
        ]

    if add_meet_link:
        event_body["isOnlineMeeting"] = True
        event_body["onlineMeetingProvider"] = "teamsForBusiness"

    resp = requests.post(
        f"{_GRAPH_BASE}/me/events",
        headers=_headers(),
        json=event_body,
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to create event: {resp.text}")

    event = resp.json()
    teams_link = ""
    if event.get("onlineMeeting"):
        teams_link = event["onlineMeeting"].get("joinUrl", "")

    return {
        "event_id": event["id"],
        "summary": event.get("subject"),
        "start": _fix_ms_datetime(event["start"]),
        "end": _fix_ms_datetime(event["end"]),
        "html_link": event.get("webLink", ""),
        "meet_link": teams_link,
    }


def update_event(
    event_id: str,
    summary: str = None,
    start_time: datetime = None,
    end_time: datetime = None,
    description: str = None,
) -> dict:
    """Update an existing Outlook calendar event."""
    patch_body = {}
    if summary:
        patch_body["subject"] = summary
    if description:
        patch_body["body"] = {"contentType": "text", "content": description}
    if start_time:
        patch_body["start"] = {"dateTime": start_time.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "Asia/Kolkata"}
    if end_time:
        patch_body["end"] = {"dateTime": end_time.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "Asia/Kolkata"}

    resp = requests.patch(
        f"{_GRAPH_BASE}/me/events/{event_id}",
        headers=_headers(),
        json=patch_body,
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to update event: {resp.text}")

    event = resp.json()
    teams_link = ""
    if event.get("onlineMeeting"):
        teams_link = event["onlineMeeting"].get("joinUrl", "")

    return {
        "event_id": event["id"],
        "summary": event.get("subject"),
        "start": event["start"].get("dateTime"),
        "end": event["end"].get("dateTime"),
        "html_link": event.get("webLink", ""),
        "meet_link": teams_link,
    }


def delete_event(event_id: str) -> bool:
    """Delete/cancel an Outlook calendar event."""
    resp = requests.delete(
        f"{_GRAPH_BASE}/me/events/{event_id}",
        headers=_headers(),
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to delete event: {resp.text}")
    return True


def list_events(
    time_min: datetime = None,
    time_max: datetime = None,
    max_results: int = 20,
) -> list[dict]:
    """List upcoming Outlook calendar events."""
    if not time_min:
        time_min = datetime.utcnow()
    if not time_max:
        time_max = time_min + timedelta(days=7)

    resp = requests.get(
        f"{_GRAPH_BASE}/me/calendarView",
        headers=_headers(),
        params={
            "startDateTime": time_min.isoformat() + "Z",
            "endDateTime": time_max.isoformat() + "Z",
            "$top": max_results,
            "$orderby": "start/dateTime",
            "$select": "id,subject,start,end,organizer,attendees,isOrganizer,isOnlineMeeting,onlineMeeting,webLink,responseStatus",
        },
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to list events: {resp.text}")

    events = resp.json().get("value", [])
    return [
        {
            "event_id": e["id"],
            "summary": e.get("subject", "(No title)"),
            "start": _fix_ms_datetime(e["start"]),
            "end": _fix_ms_datetime(e["end"]),
            "meet_link": (e.get("onlineMeeting") or {}).get("joinUrl", ""),
            "is_organizer": e.get("isOrganizer", False),
            "response_status": (e.get("responseStatus") or {}).get("response", "none"),
        }
        for e in events
    ]


def create_focus_block(
    task_title: str,
    start_time: datetime,
    duration_minutes: int = 60,
) -> dict:
    """Create a focus time block (no attendees, no Teams link)."""
    end_time = start_time + timedelta(minutes=duration_minutes)
    return create_event(
        summary=f"Focus: {task_title}",
        start_time=start_time,
        end_time=end_time,
        description=f"Blocked time for: {task_title}",
        attendees=None,
        add_meet_link=False,
    )


def respond_to_event(event_id: str, action: str, comment: str = "") -> dict:
    """Accept, decline, or tentatively accept an event. action: accept|decline|tentative"""
    if action not in ("accept", "decline", "tentative"):
        raise ValueError("action must be: accept, decline, or tentative")

    body = {"comment": comment, "sendResponse": True}
    resp = requests.post(
        f"{_GRAPH_BASE}/me/events/{event_id}/{action}",
        headers=_headers(),
        json=body,
        proxies=_PROXY,
        verify=False,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to respond to event: {resp.text}")

    return {"ok": True, "event_id": event_id, "action": action}

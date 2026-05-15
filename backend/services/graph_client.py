"""
GraphClient — Microsoft Graph API integration
  • Authenticate via MSAL client credentials flow
  • Fetch Teams meetings and transcripts
  • Fetch calendar events
"""
from __future__ import annotations
import msal
import requests
from backend.config import get_settings

settings = get_settings()

_GRAPH_BASE = "https://graph.microsoft.com/v1.0"


class GraphClient:

    def __init__(self):
        self._token: str | None = None
        self._app = None   # lazy — created only when a real API call is made

    def _get_app(self) -> msal.ConfidentialClientApplication:
        if self._app is None:
            if not settings.ms_tenant_id or settings.ms_tenant_id == "your_azure_tenant_id_here":
                raise RuntimeError(
                    "MS_TENANT_ID not configured. Fill in MS_TENANT_ID, MS_CLIENT_ID, "
                    "and MS_CLIENT_SECRET in your .env file to use Teams integration."
                )
            self._app = msal.ConfidentialClientApplication(
                client_id=settings.ms_client_id,
                client_credential=settings.ms_client_secret,
                authority=f"https://login.microsoftonline.com/{settings.ms_tenant_id}",
            )
        return self._app

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------
    def _get_token(self) -> str:
        if self._token:
            return self._token
        result = self._get_app().acquire_token_for_client(scopes=[settings.ms_graph_scope])
        if "access_token" not in result:
            raise RuntimeError(f"Graph auth failed: {result.get('error_description', result)}")
        self._token = result["access_token"]
        return self._token

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._get_token()}", "Content-Type": "application/json"}

    def _get(self, path: str, params: dict | None = None) -> dict:
        resp = requests.get(f"{_GRAPH_BASE}{path}", headers=self._headers(), params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Meetings
    # ------------------------------------------------------------------
    def list_online_meetings(self, user_id: str) -> list[dict]:
        """List recent online meetings for a user."""
        data = self._get(f"/users/{user_id}/onlineMeetings")
        return data.get("value", [])

    def get_meeting_transcript(self, user_id: str, meeting_id: str) -> str | None:
        """
        Fetch transcript for a specific online meeting.
        Returns the transcript text or None if not available.
        """
        try:
            data = self._get(f"/users/{user_id}/onlineMeetings/{meeting_id}/transcripts")
            transcripts = data.get("value", [])
            if not transcripts:
                return None
            # fetch the first transcript content
            transcript_id = transcripts[0]["id"]
            content_resp = requests.get(
                f"{_GRAPH_BASE}/users/{user_id}/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content",
                headers={**self._headers(), "Accept": "text/vtt"},
                timeout=30,
            )
            content_resp.raise_for_status()
            return content_resp.text
        except requests.HTTPError:
            return None

    # ------------------------------------------------------------------
    # Calendar
    # ------------------------------------------------------------------
    def get_calendar_events(self, user_id: str, top: int = 20) -> list[dict]:
        """Fetch upcoming calendar events for a user."""
        data = self._get(
            f"/users/{user_id}/calendar/events",
            params={"$top": top, "$orderby": "start/dateTime", "$select": "id,subject,start,end,organizer,attendees"},
        )
        return data.get("value", [])

    # ------------------------------------------------------------------
    # Teams channels / chats (optional)
    # ------------------------------------------------------------------
    def list_teams(self) -> list[dict]:
        data = self._get("/teams")
        return data.get("value", [])

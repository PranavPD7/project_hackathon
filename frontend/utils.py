"""
Shared helpers for Streamlit pages — API calls + formatting
"""
import os
import requests
import streamlit as st
from datetime import datetime

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


# ── API helpers ───────────────────────────────────────────────────────────────

def api_get(path: str, params: dict | None = None) -> dict | list | None:
    try:
        r = requests.get(f"{BACKEND_URL}{path}", params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to backend. Make sure FastAPI is running on port 8000.")
        return None
    except Exception as e:
        st.error(f"API error: {e}")
        return None


def api_post(path: str, json_body: dict) -> dict | None:
    try:
        r = requests.post(f"{BACKEND_URL}{path}", json=json_body, timeout=60)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to backend. Make sure FastAPI is running on port 8000.")
        return None
    except Exception as e:
        st.error(f"API error [{r.status_code}]: {r.text if 'r' in dir() else e}")
        return None


def api_patch(path: str, json_body: dict | None = None) -> dict | None:
    try:
        r = requests.patch(f"{BACKEND_URL}{path}", json=json_body or {}, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return None


# ── Formatting helpers ────────────────────────────────────────────────────────

PRIORITY_COLORS = {
    "Critical": "🔴",
    "High": "🟠",
    "Medium": "🟡",
    "Low": "🟢",
}

RISK_COLORS = {
    "Critical": "red",
    "High": "orange",
    "Medium": "yellow",
    "Low": "green",
}

STATUS_ICONS = {
    "Pending": "⏳",
    "In Progress": "🔄",
    "Done": "✅",
    "Blocked": "🚫",
    "Escalated": "🚨",
}


def priority_badge(priority: str) -> str:
    return f"{PRIORITY_COLORS.get(priority, '⚪')} {priority}"


def status_badge(status: str) -> str:
    return f"{STATUS_ICONS.get(status, '•')} {status}"


def fmt_date(dt_str: str | None) -> str:
    if not dt_str or dt_str == "None":
        return "—"
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y %H:%M")
    except Exception:
        return dt_str

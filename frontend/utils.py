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
    r = None
    try:
        r = requests.post(f"{BACKEND_URL}{path}", json=json_body, timeout=300)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to backend. Make sure FastAPI is running on port 8000.")
        return None
    except Exception as e:
        if r is not None:
            st.error(f"API error [{r.status_code}]: {r.text[:500]}")
        else:
            st.error(f"API error: {e}")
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


# ── Shared sidebar navigation (hides auto-nav, builds mode-aware links) ──────

def setup_sidebar():
    """Hide default Streamlit page nav and render mode-aware sidebar."""
    hide_css = """<style>[data-testid="stSidebarNav"] {display: none;}</style>"""
    st.markdown(hide_css, unsafe_allow_html=True)

    if not st.session_state.get("logged_in"):
        return

    user = st.session_state["username"]
    mode = st.session_state["mode"]

    st.sidebar.title(f"{'👔' if mode == 'Manager' else '👤'} {user}")
    st.sidebar.caption(f"Mode: **{mode}**")
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📂 Navigation")

    if mode == "Manager":
        st.sidebar.page_link("app.py", label="🏠 Home")
        st.sidebar.page_link("pages/1_Dashboard.py", label="📊 Team Dashboard")
        st.sidebar.page_link("pages/2_Ingest_Meeting.py", label="📝 Ingest Meeting")
        st.sidebar.page_link("pages/3_Tasks.py", label="✅ Tasks (Team)")
        st.sidebar.page_link("pages/4_Blockers.py", label="🚧 Blockers")
        st.sidebar.page_link("pages/5_Scheduler.py", label="📅 Scheduler")
        st.sidebar.page_link("pages/7_Follow_Ups.py", label="🔔 Follow-Ups")
        st.sidebar.page_link("pages/10_Calendar.py", label="📆 Google Calendar")
        st.sidebar.page_link("pages/11_Teams.py", label="📅 Teams Calendar")
        st.sidebar.page_link("pages/9_AI_Assistant.py", label="🤖 AI Assistant")
    else:
        st.sidebar.page_link("app.py", label="🏠 Home")
        st.sidebar.page_link("pages/1_Dashboard.py", label="📊 My Dashboard")
        st.sidebar.page_link("pages/3_Tasks.py", label="✅ My Tasks")
        st.sidebar.page_link("pages/10_Calendar.py", label="📆 Google Calendar")
        st.sidebar.page_link("pages/11_Teams.py", label="📅 Teams Calendar")

    st.sidebar.markdown("---")
    if st.sidebar.button("🚪 Logout"):
        for key in ["logged_in", "username", "mode"]:
            st.session_state.pop(key, None)
        st.rerun()

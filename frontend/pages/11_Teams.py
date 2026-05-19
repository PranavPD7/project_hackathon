"""
Page 11 — Microsoft Teams: OAuth connect + view/create Outlook Calendar events with Teams links
"""
import streamlit as st
import sys, os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import api_get, api_post, fmt_date, setup_sidebar

st.set_page_config(page_title="Teams Calendar", page_icon="📅", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()

st.title("📅 Microsoft Teams Calendar")

# ── Check connection status ───────────────────────────────────────────────────
status = api_get("/teams/status")
connected = status.get("connected", False) if status else False
profile = status.get("profile", {}) if status else {}

# ── Handle OAuth callback (code in URL) ──────────────────────────────────────
query_params = st.query_params
if "code" in query_params:
    code = query_params["code"]
    with st.spinner("Connecting to Microsoft Teams..."):
        import requests
        resp = requests.get(
            f"http://localhost:8000/teams/callback",
            params={"code": code},
        )
        if resp.status_code == 200:
            st.success("Microsoft Teams connected successfully!")
            connected = True
            st.query_params.clear()
            st.rerun()
        else:
            st.error(f"OAuth failed: {resp.text}")

# ── Not connected: show connect button ────────────────────────────────────────
if not connected:
    st.warning("Microsoft Teams is not connected yet.")
    st.markdown("Connect your Microsoft account to enable Teams meetings and Outlook calendar sync.")

    auth_data = api_get("/teams/auth-url")
    if auth_data:
        auth_url = auth_data.get("auth_url", "")
        st.markdown(f'### [🔗 Connect Microsoft Teams]({auth_url})')
        st.info("Click the link above to authorize access. You'll be redirected back here.")
    st.stop()

# ── Connected: show calendar features ─────────────────────────────────────────
display_name = profile.get("displayName", "")
email = profile.get("mail") or profile.get("userPrincipalName", "")
st.success(f"✅ Microsoft Teams connected — {display_name} ({email})")
st.markdown("---")

tab1, tab2, tab3 = st.tabs(["📋 Upcoming Events", "➕ Create Event", "🎯 Create Focus Block"])

# ── Tab 1: List events ────────────────────────────────────────────────────────
with tab1:
    st.subheader("Upcoming Events (Next 7 Days)")
    events_data = api_get("/teams/events?days=7")
    if events_data:
        events = events_data.get("events", [])
        if events:
            for e in events:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{e['summary']}**")
                    start = e.get("start", "")[:16].replace("T", " ")
                    end = e.get("end", "")[:16].split("T")[1] if "T" in e.get("end", "") else ""
                    st.caption(f"📅 {start} → {end}")
                with col2:
                    if e.get("meet_link"):
                        st.markdown(f"[Join Teams]({e['meet_link']})")
                st.divider()
        else:
            st.info("No upcoming events in the next 7 days.")
    else:
        st.error("Failed to fetch events.")

# ── Tab 2: Create event ──────────────────────────────────────────────────────
with tab2:
    st.subheader("Create a New Event")
    with st.form("create_teams_event"):
        summary = st.text_input("Event Title")
        col1, col2 = st.columns(2)
        with col1:
            date = st.date_input("Date", value=datetime.now().date())
            start_hour = st.number_input("Start Hour (24h)", min_value=0, max_value=23, value=10)
        with col2:
            duration = st.number_input("Duration (minutes)", min_value=15, max_value=480, value=60, step=15)
            add_teams = st.checkbox("Add Teams meeting link", value=True)
        attendees_str = st.text_input("Attendees (comma-separated emails)", "")

        if st.form_submit_button("Create Event"):
            if not summary:
                st.error("Event title is required.")
            else:
                start_dt = datetime.combine(date, datetime.min.time().replace(hour=start_hour))
                end_dt = start_dt + timedelta(minutes=duration)
                attendees = [e.strip() for e in attendees_str.split(",") if e.strip()]

                result = api_post("/teams/events", {
                    "summary": summary,
                    "start_time": start_dt.isoformat(),
                    "end_time": end_dt.isoformat(),
                    "attendees": attendees,
                    "add_meet_link": add_teams,
                })
                if result:
                    st.success(f"Event created: **{result.get('summary')}**")
                    if result.get("meet_link"):
                        st.markdown(f"[🔗 Join Teams Meeting]({result['meet_link']})")
                else:
                    st.error("Failed to create event.")

# ── Tab 3: Create focus block ────────────────────────────────────────────────
with tab3:
    st.subheader("Block Focus Time")
    with st.form("create_teams_focus"):
        task = st.text_input("What will you work on?")
        col1, col2 = st.columns(2)
        with col1:
            date = st.date_input("Date", value=datetime.now().date(), key="focus_date")
            start_hour = st.number_input("Start Hour (24h)", min_value=0, max_value=23, value=9, key="focus_hour")
        with col2:
            duration = st.number_input("Duration (minutes)", min_value=15, max_value=480, value=120, step=15, key="focus_dur")

        if st.form_submit_button("Create Focus Block"):
            if not task:
                st.error("Task title is required.")
            else:
                start_dt = datetime.combine(date, datetime.min.time().replace(hour=start_hour))
                result = api_post("/teams/focus-block", {
                    "task_title": task,
                    "start_time": start_dt.isoformat(),
                    "duration_minutes": duration,
                })
                if result:
                    st.success(f"Focus block created: **{result.get('summary')}**")
                else:
                    st.error("Failed to create focus block.")

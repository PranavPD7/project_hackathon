"""
Page 10 — Google Calendar: OAuth connect + view/create events
"""
import streamlit as st
import sys, os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import api_get, api_post, fmt_date, setup_sidebar

st.set_page_config(page_title="Calendar", page_icon="📆", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()

st.title("📆 Google Calendar Integration")

# ── Check connection status ───────────────────────────────────────────────────
status = api_get("/calendar/status")
connected = status.get("connected", False) if status else False

# ── Handle OAuth callback (code in URL) ──────────────────────────────────────
query_params = st.query_params
if "code" in query_params:
    code = query_params["code"]
    with st.spinner("Connecting to Google Calendar..."):
        import requests
        resp = requests.get(
            f"http://localhost:8000/calendar/callback",
            params={"code": code},
        )
        if resp.status_code == 200:
            st.success("Google Calendar connected successfully!")
            connected = True
            st.query_params.clear()
            st.rerun()
        else:
            st.error(f"OAuth failed: {resp.text}")

# ── Not connected: show connect button ────────────────────────────────────────
if not connected:
    st.warning("Google Calendar is not connected yet.")
    st.markdown("Connect your Google account to enable meeting scheduling and calendar sync.")
    
    auth_data = api_get("/calendar/auth-url")
    if auth_data:
        auth_url = auth_data.get("auth_url", "")
        st.markdown(f'### [🔗 Connect Google Calendar]({auth_url})')
        st.info("Click the link above to authorize access. You'll be redirected back here.")
    st.stop()

# ── Connected: show calendar features ─────────────────────────────────────────
st.success("✅ Google Calendar connected")
st.markdown("---")

tab1, tab2, tab3 = st.tabs(["📋 Upcoming Events", "➕ Create Event", "🎯 Create Focus Block"])

# ── Tab 1: List events ────────────────────────────────────────────────────────
with tab1:
    st.subheader("Upcoming Events (Next 7 Days)")
    events_data = api_get("/calendar/events?days=7")
    if events_data:
        events = events_data.get("events", [])
        if events:
            for e in events:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{e['summary']}**")
                    st.caption(f"📅 {e['start']} → {e['end']}")
                with col2:
                    if e.get("meet_link"):
                        st.markdown(f"[Join Meet]({e['meet_link']})")
                st.divider()
        else:
            st.info("No upcoming events in the next 7 days.")
    else:
        st.error("Failed to fetch events.")

# ── Tab 2: Create event ──────────────────────────────────────────────────────
with tab2:
    st.subheader("Schedule a Meeting")
    with st.form("create_event_form"):
        summary = st.text_input("Meeting title", placeholder="e.g., Architecture walkthrough with Ravi")
        col1, col2 = st.columns(2)
        with col1:
            date = st.date_input("Date", value=datetime.now().date() + timedelta(days=1))
            start_hour = st.selectbox("Start hour", list(range(8, 20)), index=2)
        with col2:
            duration = st.selectbox("Duration (minutes)", [15, 30, 45, 60, 90, 120], index=2)
            add_meet = st.checkbox("Add Google Meet link", value=True)
        
        attendees_str = st.text_input("Attendees (comma-separated emails)", placeholder="ravi@example.com, sarah@example.com")
        description = st.text_area("Description (optional)", placeholder="Discuss architecture changes...")
        
        submitted = st.form_submit_button("📅 Create Event", type="primary")
        if submitted and summary:
            start_time = datetime.combine(date, datetime.min.time().replace(hour=start_hour))
            end_time = start_time + timedelta(minutes=duration)
            attendees = [a.strip() for a in attendees_str.split(",") if a.strip()] if attendees_str else []
            
            payload = {
                "summary": summary,
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "description": description,
                "attendees": attendees,
                "add_meet_link": add_meet,
            }
            result = api_post("/calendar/events", payload)
            if result:
                st.success(f"✅ Event created: **{result.get('summary')}**")
                if result.get("meet_link"):
                    st.markdown(f"📹 **Meet link:** {result['meet_link']}")
                st.markdown(f"🔗 [Open in Google Calendar]({result.get('html_link', '')})")

# ── Tab 3: Focus block ───────────────────────────────────────────────────────
with tab3:
    st.subheader("Block Focus Time")
    st.markdown("Create a calendar block for deep work on a task (no attendees, no Meet link).")
    with st.form("focus_block_form"):
        task_title = st.text_input("Task to focus on", placeholder="e.g., Implement Stripe webhook handler")
        col1, col2 = st.columns(2)
        with col1:
            fb_date = st.date_input("Date", value=datetime.now().date() + timedelta(days=1), key="fb_date")
            fb_hour = st.selectbox("Start hour", list(range(8, 20)), index=2, key="fb_hour")
        with col2:
            fb_duration = st.selectbox("Duration (minutes)", [30, 60, 90, 120, 180], index=2, key="fb_dur")
        
        fb_submitted = st.form_submit_button("🎯 Block Time", type="primary")
        if fb_submitted and task_title:
            fb_start = datetime.combine(fb_date, datetime.min.time().replace(hour=fb_hour))
            payload = {
                "task_title": task_title,
                "start_time": fb_start.isoformat(),
                "duration_minutes": fb_duration,
            }
            result = api_post("/calendar/focus-block", payload)
            if result:
                st.success(f"✅ Focus block created: **{result.get('summary')}**")
                st.markdown(f"🔗 [Open in Google Calendar]({result.get('html_link', '')})")

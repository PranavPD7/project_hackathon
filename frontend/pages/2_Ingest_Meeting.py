"""
Page 2 — Ingest Meeting: manual transcript upload or Teams pull
"""
import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_post, fmt_date, setup_sidebar

st.set_page_config(page_title="Ingest Meeting", page_icon="📝", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()
if st.session_state.get("mode") != "Manager":
    st.error("This page is only available in Manager mode.")
    st.stop()

setup_sidebar()

st.title("📝 Ingest Meeting")
st.markdown("Paste a transcript or pull live from Microsoft Teams. The AI pipeline runs automatically.")
st.markdown("---")

tab_manual, tab_teams = st.tabs(["📄 Manual Transcript Upload", "🔗 Pull from Microsoft Teams"])

# ── Tab 1: Manual ─────────────────────────────────────────────────────────────
with tab_manual:
    with st.form("manual_ingest_form"):
        title = st.text_input("Meeting Title *", placeholder="e.g. Sprint Planning — Week 22")
        organizer = st.text_input("Organizer / Host", placeholder="e.g. Pranav")
        meeting_date = st.date_input("Meeting Date")
        transcript = st.text_area(
            "Transcript *",
            height=300,
            placeholder=(
                "Paste the meeting transcript here...\n\n"
                "Example:\n"
                "Pranav: We need to fix the deployment issue by Friday.\n"
                "John: The production instability is caused by the staging mismatch.\n"
                "Manager: This is blocking the release. High priority."
            ),
        )
        submitted = st.form_submit_button("🚀 Run AI Pipeline", type="primary")

    if submitted:
        if not title or not transcript:
            st.error("Meeting title and transcript are required.")
        else:
            with st.spinner("Running AI pipeline — summarizing, extracting tasks, generating embeddings..."):
                result = api_post("/meetings/ingest", {
                    "title": title,
                    "transcript": transcript,
                    "source": "manual",
                    "organizer": organizer or None,
                    "meeting_date": str(meeting_date) + "T00:00:00",
                })
            if result:
                st.success(f"✅ Meeting ingested successfully! ID: `{result['id']}`")
                col1, col2, col3 = st.columns(3)
                col1.metric("Tasks Extracted", result.get("task_count", 0))
                col2.metric("Blockers Found", result.get("blocker_count", 0))
                col3.metric("Risk Level", result.get("risk_level", "—"))
                st.markdown("### 📋 AI Summary")
                st.markdown(result.get("summary", "_No summary generated._"))

# ── Tab 2: Teams ──────────────────────────────────────────────────────────────
with tab_teams:
    st.info(
        "Requires Microsoft Graph API credentials in `.env` — "
        "`MS_TENANT_ID`, `MS_CLIENT_ID`, `MS_CLIENT_SECRET`"
    )
    with st.form("teams_ingest_form"):
        user_id = st.text_input("Teams User ID (Azure Object ID)", placeholder="e.g. abc123-...")
        meeting_id = st.text_input("Teams Meeting ID", placeholder="e.g. MSoxxx...")
        meeting_title = st.text_input("Meeting Title", placeholder="e.g. Daily Standup")
        teams_submitted = st.form_submit_button("🔗 Pull & Ingest from Teams", type="primary")

    if teams_submitted:
        if not user_id or not meeting_id:
            st.error("User ID and Meeting ID are required.")
        else:
            with st.spinner("Fetching transcript from Teams and running AI pipeline..."):
                result = api_post("/graph/ingest-from-teams", {
                    "user_id": user_id,
                    "meeting_id": meeting_id,
                    "meeting_title": meeting_title or "Teams Meeting",
                })
            if result:
                st.success(f"✅ Teams meeting ingested! ID: `{result['id']}`")
                col1, col2, col3 = st.columns(3)
                col1.metric("Tasks Extracted", result.get("task_count", 0))
                col2.metric("Blockers Found", result.get("blocker_count", 0))
                col3.metric("Risk Level", result.get("risk_level", "—"))

"""
Page 7 — Follow-Ups: view pending follow-ups, mark as sent, filter by type
"""
import streamlit as st
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, api_patch, fmt_date, setup_sidebar

st.set_page_config(page_title="Follow-Ups", page_icon="🔔", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()
if st.session_state.get("mode") != "Manager":
    st.error("This page is only available in Manager mode.")
    st.stop()

setup_sidebar()

st.title("🔔 Follow-Ups & Escalations")
st.markdown("All auto-generated follow-up actions from the AI pipeline and scheduling engine.")
st.markdown("---")

col1, col2 = st.columns(2)
with col1:
    unsent_only = st.checkbox("Show unsent only", value=True)
with col2:
    type_filter = st.selectbox(
        "Filter by type",
        ["All", "sync", "escalation", "reminder", "email", "notification"],
    )

params = {"unsent_only": unsent_only}
if type_filter != "All":
    params["follow_up_type"] = type_filter

followups = api_get("/followups/", params=params) or []

TYPE_ICONS = {
    "sync": "🔄",
    "escalation": "🚨",
    "reminder": "⏰",
    "email": "📧",
    "notification": "🔔",
}

if not followups:
    st.success("No pending follow-ups! All clear. ✅")
else:
    st.markdown(f"**{len(followups)} follow-up(s)**")
    for fu in followups:
        icon = TYPE_ICONS.get(fu.get("follow_up_type", "sync"), "📌")
        sent_badge = "✅ Sent" if fu.get("is_sent") else "⏳ Pending"
        fu_type = fu.get("follow_up_type", "sync").upper()

        with st.expander(f"{icon} [{fu_type}] {fu['description'][:80]}... — {sent_badge}"):
            col_a, col_b, col_c = st.columns(3)
            col_a.markdown(f"**Type:** {fu.get('follow_up_type', '—')}")
            col_b.markdown(f"**Assignee:** {fu.get('assignee') or '—'}")
            col_c.markdown(f"**Due:** {fmt_date(fu.get('due_date'))}")
            st.markdown(f"**Description:** {fu['description']}")
            st.markdown(f"**Created:** {fmt_date(fu.get('created_at'))}")

            if not fu.get("is_sent"):
                if st.button(f"✅ Mark as Sent", key=f"sent_{fu['id']}"):
                    result = api_patch(f"/followups/{fu['id']}/mark-sent")
                    if result:
                        st.success("Marked as sent!")
                        st.rerun()

st.markdown("---")
st.subheader("📊 Follow-Up Summary")
all_followups = api_get("/followups/") or []
if all_followups:
    type_counts = {}
    for fu in all_followups:
        t = fu.get("follow_up_type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1

    import plotly.express as px
    fig = px.pie(
        values=list(type_counts.values()),
        names=list(type_counts.keys()),
        title="Follow-Up Types Distribution",
    )
    st.plotly_chart(fig, use_container_width=True)

"""
Page 4 — Blockers: view open blockers, resolve, detect recurring
"""
import streamlit as st
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, api_patch, api_post, fmt_date, setup_sidebar

st.set_page_config(page_title="Blockers", page_icon="🚧", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()
if st.session_state.get("mode") != "Manager":
    st.error("This page is only available in Manager mode.")
    st.stop()

setup_sidebar()

st.title("🚧 Blockers")
st.markdown("---")

show_resolved = st.checkbox("Show resolved blockers", value=False)
blockers = api_get("/blockers/", params={"unresolved_only": not show_resolved}) or []

if not blockers:
    st.success("No open blockers! Everything is clear. ✅")
else:
    for b in blockers:
        severity = b.get("severity", "Medium")
        color_map = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}
        icon = color_map.get(severity, "⚪")
        recurring_badge = " 🔁 **RECURRING**" if b.get("is_recurring") else ""
        resolved_badge = " ✅ Resolved" if b.get("is_resolved") else ""

        with st.expander(f"{icon} {b['description'][:80]}...{recurring_badge}{resolved_badge}"):
            col1, col2, col3 = st.columns(3)
            col1.markdown(f"**Severity:** {severity}")
            col2.markdown(f"**Recurrence Count:** {b.get('recurrence_count', 1)}")
            col3.markdown(f"**Reported:** {fmt_date(b.get('created_at'))}")
            st.markdown(f"**Full Description:** {b['description']}")

            if not b.get("is_resolved"):
                if st.button(f"✅ Mark Resolved", key=f"resolve_{b['id']}"):
                    result = api_patch(f"/blockers/{b['id']}/resolve")
                    if result:
                        st.success("Blocker resolved!")
                        st.rerun()

st.markdown("---")
with st.expander("➕ Add Blocker Manually"):
    with st.form("add_blocker_form"):
        b_desc = st.text_area("Blocker Description *")
        b_severity = st.selectbox("Severity", ["Low", "Medium", "High", "Critical"], index=2)
        b_submitted = st.form_submit_button("Add Blocker")
    if b_submitted:
        if not b_desc:
            st.error("Description is required.")
        else:
            result = api_post("/blockers/", {"description": b_desc, "severity": b_severity})
            if result:
                recurrence = result.get("recurrence_count", 1)
                if recurrence > 1:
                    st.warning(f"⚠️ This matches an existing blocker! Recurrence count: {recurrence}")
                else:
                    st.success(f"Blocker added: `{result['id']}`")
                st.rerun()

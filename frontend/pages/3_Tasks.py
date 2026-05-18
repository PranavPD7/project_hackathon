"""
Page 3 — Tasks: view, filter, update status/priority
"""
import streamlit as st
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, api_patch, api_post, priority_badge, status_badge, fmt_date, setup_sidebar

st.set_page_config(page_title="Tasks", page_icon="✅", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()

st.title("✅ Tasks")
st.caption(f"Signed in as **{st.session_state['username']}** | Mode: {st.session_state['mode']}")
st.markdown("---")

# ── Filters ───────────────────────────────────────────────────────────────────
_user = st.session_state["username"]
_mode = st.session_state["mode"]

col1, col2, col3 = st.columns(3)
with col1:
    status_filter = st.selectbox("Filter by Status", ["All", "Pending", "In Progress", "Blocked", "Escalated", "Done"])
with col2:
    priority_filter = st.selectbox("Filter by Priority", ["All", "Critical", "High", "Medium", "Low"])
with col3:
    if _mode == "Manager":
        owner_filter = st.text_input("Filter by Owner", placeholder="e.g. Pranav")
    else:
        owner_filter = _user
        st.text_input("Owner", value=_user, disabled=True)

params = {}
if status_filter != "All":
    params["status_filter"] = status_filter
if priority_filter != "All":
    params["priority"] = priority_filter
if owner_filter:
    params["owner"] = owner_filter

tasks = api_get("/tasks/", params=params) or []

st.markdown(f"**{len(tasks)} task(s) found**")

if not tasks:
    st.info("No tasks match the current filters.")
else:
    # ── Task table ────────────────────────────────────────────────────────────
    df = pd.DataFrame([{
        "ID": t["id"][:8] + "...",
        "full_id": t["id"],
        "Task": t["title"],
        "Owner": t.get("owner") or "—",
        "Priority": t.get("priority", "—"),
        "Score": round(t.get("priority_score", 0), 3),
        "Deadline": fmt_date(t.get("deadline")),
        "Status": t.get("status", "—"),
        "Escalations": t.get("escalation_count", 0),
    } for t in tasks])

    st.dataframe(
        df.drop(columns=["full_id"]),
        use_container_width=True,
        height=400,
    )

    st.markdown("---")
    st.subheader("✏️ Update Task")
    task_options = {f"{t['title'][:60]} ({t['id'][:8]})": t["id"] for t in tasks}
    selected_label = st.selectbox("Select task to update", list(task_options.keys()))
    selected_id = task_options[selected_label]
    selected_task = next(t for t in tasks if t["id"] == selected_id)

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        new_status = st.selectbox(
            "New Status",
            ["Pending", "In Progress", "Done", "Blocked", "Escalated"],
            index=["Pending", "In Progress", "Done", "Blocked", "Escalated"].index(selected_task.get("status", "Pending")),
        )
    with col_b:
        new_priority = st.selectbox(
            "New Priority",
            ["Low", "Medium", "High", "Critical"],
            index=["Low", "Medium", "High", "Critical"].index(selected_task.get("priority", "Medium")),
        )
    with col_c:
        new_owner = st.text_input("Owner", value=selected_task.get("owner") or "", key="edit_owner")

    if st.button("💾 Save Changes", type="primary"):
        result = api_patch(f"/tasks/{selected_id}", {
            "status": new_status,
            "priority": new_priority,
            "owner": new_owner or None,
        })
        if result:
            st.success("Task updated!")
            st.rerun()

# ── Add manual task ────────────────────────────────────────────────────────────
st.markdown("---")
with st.expander("➕ Add Manual Task"):
    with st.form("add_task_form"):
        t_title = st.text_input("Task Title *")
        t_owner = st.text_input("Owner")
        t_deadline = st.text_input("Deadline (e.g. Friday, 2024-06-01)")
        t_priority = st.selectbox("Priority", ["Low", "Medium", "High", "Critical"], index=1)
        t_dep = st.text_input("Dependencies (optional)")
        add_submitted = st.form_submit_button("Add Task")
    if add_submitted:
        if not t_title:
            st.error("Task title is required.")
        else:
            result = api_post("/tasks/", {
                "title": t_title,
                "owner": t_owner or None,
                "deadline_raw": t_deadline or None,
                "priority": t_priority,
                "dependency": t_dep or None,
            })
            if result:
                st.success(f"Task added: `{result['id']}`")
                st.rerun()

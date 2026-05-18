"""
Page 1 — Dashboard: Mode-aware (Manager=team overview, User=personal dashboard)
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, api_post, api_patch, fmt_date, RISK_COLORS, setup_sidebar

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")

# ── Auth check ────────────────────────────────────────────────────────────────────────────
if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()
user = st.session_state["username"]
mode = st.session_state["mode"]


# ══════════════════════════════════════════════════════════════════════════════
# MANAGER MODE — Team Overview
# ══════════════════════════════════════════════════════════════════════════════
if mode == "Manager":
    st.title("📊 Team Dashboard")
    st.caption(f"Signed in as **{user}** (Manager)")

    # ── Load data ─────────────────────────────────────────────────────────────
    meetings = api_get("/meetings/") or []
    tasks = api_get("/tasks/") or []
    blockers = api_get("/blockers/") or []
    followups = api_get("/followups/", params={"unsent_only": True}) or []
    at_risk = api_get("/scheduler/deadline-risks") or {}
    at_risk_tasks = at_risk.get("at_risk_tasks", []) if isinstance(at_risk, dict) else []

    # ── KPI row ───────────────────────────────────────────────────────────────
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("📋 Meetings", len(meetings))
    col2.metric("✅ Total Tasks", len(tasks))
    open_tasks = [t for t in tasks if t.get("status") != "Done"]
    col3.metric("⏳ Open Tasks", len(open_tasks))
    col4.metric("🚧 Blockers", len(blockers))
    col5.metric("🔔 Follow-Ups", len(followups))
    st.markdown("---")

    # ── Charts ────────────────────────────────────────────────────────────────
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Risk Level Distribution")
        if meetings:
            risk_counts = {}
            for m in meetings:
                r = m.get("risk_level", "Low")
                risk_counts[r] = risk_counts.get(r, 0) + 1
            fig = px.pie(
                values=list(risk_counts.values()),
                names=list(risk_counts.keys()),
                color=list(risk_counts.keys()),
                color_discrete_map={"Critical": "#e74c3c", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#2ecc71"},
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No meetings yet.")

    with col_right:
        st.subheader("Task Priority Breakdown")
        if tasks:
            priority_counts = {}
            for t in tasks:
                p = t.get("priority", "Medium")
                priority_counts[p] = priority_counts.get(p, 0) + 1
            fig2 = px.bar(
                x=list(priority_counts.keys()),
                y=list(priority_counts.values()),
                color=list(priority_counts.keys()),
                color_discrete_map={"Critical": "#e74c3c", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#2ecc71"},
                labels={"x": "Priority", "y": "Count"},
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No tasks yet.")

    st.markdown("---")

    # ── Deadline risk alerts ──────────────────────────────────────────────────
    if at_risk_tasks:
        st.subheader(f"⚠️ Deadline Risk Alerts ({len(at_risk_tasks)})")
        for t in at_risk_tasks[:5]:
            st.warning(
                f"**{t.get('title')}** | Owner: {t.get('owner', '—')} | "
                f"Deadline: {fmt_date(t.get('deadline'))} | "
                f"Risk Score: {t.get('deadline_proximity', 0):.0%}"
            )

    # ── Recent meetings ───────────────────────────────────────────────────────
    st.subheader("📋 Recent Meetings")
    if meetings:
        df = pd.DataFrame([{
            "Title": m["title"],
            "Date": fmt_date(m.get("meeting_date")),
            "Risk": m.get("risk_level", "—"),
            "Tasks": m.get("task_count", 0),
            "Blockers": m.get("blocker_count", 0),
        } for m in meetings[:10]])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No meetings ingested yet. Go to **📝 Ingest Meeting** to get started.")

    # ── Top priority tasks ────────────────────────────────────────────────────
    st.subheader("🔝 Top Priority Open Tasks")
    top_tasks = sorted(open_tasks, key=lambda x: x.get("priority_score", 0), reverse=True)[:8]
    if top_tasks:
        df2 = pd.DataFrame([{
            "Task": t["title"],
            "Owner": t.get("owner", "—"),
            "Priority": t.get("priority", "—"),
            "Score": round(t.get("priority_score", 0), 3),
            "Deadline": fmt_date(t.get("deadline")),
            "Status": t.get("status", "—"),
        } for t in top_tasks])
        st.dataframe(df2, use_container_width=True)
    else:
        st.success("No open tasks! 🎉")


# ══════════════════════════════════════════════════════════════════════════════
# USER MODE — Personal Dashboard
# ══════════════════════════════════════════════════════════════════════════════
else:
    st.title(f"📊 My Dashboard")
    st.caption(f"Signed in as **{user}**")

    # ── Personal Status ───────────────────────────────────────────────────────
    st.header("📈 My Status")
    try:
        status = api_get(f"/planner/my-status?user={user}")
        if isinstance(status, dict) and "pending" in status:
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("⏳ Pending", status.get("pending", 0))
            col2.metric("🔄 In Progress", status.get("in_progress", 0))
            col3.metric("✅ Done", status.get("done", 0))
            col4.metric("📈 Completion", status.get("completion_rate", "N/A"))

            urgent = status.get("urgent_deadlines", [])
            if urgent:
                st.warning(f"⚠️ {len(urgent)} task(s) due in the next 3 days!")
                for u in urgent:
                    st.write(f"  - **{u['title']}** — due {u['deadline'][:10]} ({u['priority']})")
        else:
            st.info("No task data found yet.")
    except Exception as e:
        st.error(f"Backend error: {e}")

    st.divider()

    # ── My Tasks ──────────────────────────────────────────────────────────────
    st.header("📋 My Tasks")
    tasks = api_get(f"/tasks/?owner={user}") or []
    pending = [t for t in tasks if t.get("status") != "Done"]
    done = [t for t in tasks if t.get("status") == "Done"]

    if pending:
        pending.sort(key=lambda x: x.get("priority_score", 0), reverse=True)
        for t in pending:
            priority_colors = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}
            icon = priority_colors.get(t.get("priority", ""), "⚪")
            dl = t.get("deadline", "")
            dl_str = f" | Due: {dl[:10]}" if dl else ""
            score = t.get("priority_score", 0)

            col1, col2, col3 = st.columns([6, 2, 2])
            with col1:
                st.write(f"{icon} **{t['title']}**{dl_str}")
            with col2:
                st.caption(f"Score: {score:.2f} | {t.get('status', '')}")
            with col3:
                if st.button("✅ Done", key=f"done_{t['id']}"):
                    api_patch(f"/tasks/{t['id']}", {"status": "Done"})
                    st.rerun()
    else:
        st.success("All caught up! No pending tasks. 🎉")

    if done:
        with st.expander(f"✅ Completed ({len(done)})"):
            for t in done:
                st.write(f"~~{t['title']}~~")

    st.divider()

    # ── Plan My Day ───────────────────────────────────────────────────────────
    st.header("📅 Plan My Day")
    col1, col2 = st.columns([3, 1])
    with col2:
        hours = st.number_input("Hours available", min_value=1, max_value=12, value=8)
    with col1:
        plan_btn = st.button("🧠 Generate AI Daily Plan", type="primary", use_container_width=True)

    if plan_btn:
        with st.spinner("AI is planning your day..."):
            result = api_post("/planner/my-plan", {"user": user, "hours_available": hours})
            if isinstance(result, dict) and "plan" in result:
                st.success(f"Plan generated — {result.get('tasks_count', 0)} tasks considered")
                st.markdown(result["plan"])
            else:
                st.error(f"Failed: {result}")

    st.divider()

    # ── Plan My Week ──────────────────────────────────────────────────────────
    st.header("📆 Plan My Week")
    col1, col2 = st.columns([3, 1])
    with col2:
        hrs_day = st.number_input("Hours/day", min_value=1, max_value=10, value=6)
    with col1:
        week_btn = st.button("🧠 Generate AI Weekly Plan", use_container_width=True)

    if week_btn:
        with st.spinner("AI is planning your week..."):
            result = api_post("/planner/weekly-plan", {"user": user, "hours_per_day": hrs_day})
            if isinstance(result, dict) and "plan" in result:
                st.success(f"Weekly plan — {result.get('tasks_count', 0)} tasks distributed")
                st.markdown(result["plan"])
            else:
                st.error(f"Failed: {result}")

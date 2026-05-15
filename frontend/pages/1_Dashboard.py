"""
Page 1 — Dashboard overview: meetings, task stats, risk summary, recent alerts
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, priority_badge, status_badge, fmt_date, RISK_COLORS

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")
st.title("📊 Dashboard")
st.markdown("---")

# ── Load data ─────────────────────────────────────────────────────────────────
meetings = api_get("/meetings/") or []
tasks = api_get("/tasks/") or []
blockers = api_get("/blockers/") or []
followups = api_get("/followups/", params={"unsent_only": True}) or []
at_risk = api_get("/scheduler/deadline-risks") or {}
at_risk_tasks = at_risk.get("at_risk_tasks", []) if isinstance(at_risk, dict) else []

# ── KPI row ───────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("📋 Total Meetings", len(meetings))
col2.metric("✅ Total Tasks", len(tasks))
open_tasks = [t for t in tasks if t.get("status") != "Done"]
col3.metric("⏳ Open Tasks", len(open_tasks))
col4.metric("🚧 Open Blockers", len(blockers))
col5.metric("🔔 Pending Follow-Ups", len(followups))

st.markdown("---")

# ── Risk + Priority charts ────────────────────────────────────────────────────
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

# ── Deadline risk alerts ───────────────────────────────────────────────────────
if at_risk_tasks:
    st.subheader(f"⚠️ Deadline Risk Alerts ({len(at_risk_tasks)})")
    for t in at_risk_tasks[:5]:
        st.warning(
            f"**{t.get('title')}** | Owner: {t.get('owner', '—')} | "
            f"Deadline: {fmt_date(t.get('deadline'))} | "
            f"Risk Score: {t.get('deadline_proximity', 0):.0%}"
        )

# ── Recent meetings ────────────────────────────────────────────────────────────
st.subheader("📋 Recent Meetings")
if meetings:
    df = pd.DataFrame([{
        "Title": m["title"],
        "Date": fmt_date(m.get("meeting_date")),
        "Risk": m.get("risk_level", "—"),
        "Tasks": m.get("task_count", 0),
        "Blockers": m.get("blocker_count", 0),
        "Source": m.get("source", "—"),
    } for m in meetings[:10]])
    st.dataframe(df, use_container_width=True)
else:
    st.info("No meetings ingested yet. Go to **📝 Ingest Meeting** to get started.")

# ── Top priority tasks ─────────────────────────────────────────────────────────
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

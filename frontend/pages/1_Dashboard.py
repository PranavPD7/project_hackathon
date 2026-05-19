"""
Page 1 — Dashboard: Mode-aware (Manager=team overview, User=personal dashboard)
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import api_get, api_post, api_patch, fmt_date, RISK_COLORS, setup_sidebar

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
# USER MODE — Personal Dashboard with AI Assistant
# ══════════════════════════════════════════════════════════════════════════════
else:
    st.title(f"👋 Hey {user}!")

    # ── Load task data ────────────────────────────────────────────────────────
    tasks = api_get(f"/tasks/?owner={user}") or []
    pending = [t for t in tasks if t.get("status") != "Done"]
    done_tasks = [t for t in tasks if t.get("status") == "Done"]

    # ── Deadline Reminders (top banner) ───────────────────────────────────────
    from datetime import datetime, timedelta
    now = datetime.now()
    urgent_tasks = []
    blocked_tasks = []

    # Fetch active blockers to identify externally blocked tasks
    blockers_list = api_get("/blockers/", params={"unresolved_only": True}) or []
    blocker_descriptions = [b.get("description", "").lower() for b in blockers_list]

    for t in pending:
        title_lower = t.get("title", "").lower()
        # Check if this task is externally blocked
        is_blocked = any(
            title_lower in desc or desc in title_lower
            for desc in blocker_descriptions
            if desc
        ) or t.get("dependency")

        if is_blocked:
            blocked_tasks.append({"title": t["title"], "priority": t.get("priority", "")})
            continue

        dl = t.get("deadline")
        if dl:
            try:
                deadline_dt = datetime.fromisoformat(dl.replace("Z", "+00:00")).replace(tzinfo=None)
                hours_left = (deadline_dt - now).total_seconds() / 3600
                if hours_left <= 24 and hours_left > 0:
                    urgent_tasks.append({"title": t["title"], "deadline": dl[:10], "priority": t.get("priority", ""), "hours_left": hours_left})
            except Exception:
                pass

    if urgent_tasks:
        st.warning(f"⏰ **{len(urgent_tasks)} task(s) due within 24 hours!**")
        for u in sorted(urgent_tasks, key=lambda x: x["hours_left"]):
            st.markdown(f"  ⚠️ **Due in {int(u['hours_left'])}h**: {u['title']} — deadline {u['deadline']} ({u['priority']})")

    if blocked_tasks:
        st.info(f"🚧 **{len(blocked_tasks)} task(s) blocked by external dependencies:**")
        for b in blocked_tasks:
            st.markdown(f"  🔒 {b['title']} ({b['priority']})")

    if urgent_tasks or blocked_tasks:
        st.divider()

    # ── KPI Metrics ───────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("⏳ Pending", len([t for t in pending if t.get("status") == "Pending"]))
    col2.metric("🔄 In Progress", len([t for t in pending if t.get("status") == "In Progress"]))
    col3.metric("✅ Done", len(done_tasks))
    completion = f"{len(done_tasks)*100//(len(tasks) or 1)}%" if tasks else "N/A"
    col4.metric("📈 Completion", completion)

    # ── Charts Row ────────────────────────────────────────────────────────────
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Task Priority Breakdown")
        if tasks:
            priority_counts = {}
            for t in tasks:
                p = t.get("priority", "Medium")
                priority_counts[p] = priority_counts.get(p, 0) + 1
            fig = px.pie(
                values=list(priority_counts.values()),
                names=list(priority_counts.keys()),
                color=list(priority_counts.keys()),
                color_discrete_map={"Critical": "#e74c3c", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#2ecc71"},
                hole=0.4,
            )
            fig.update_layout(margin=dict(t=20, b=20, l=20, r=20))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No tasks yet.")

    with col_right:
        st.subheader("Task Status Overview")
        if tasks:
            status_counts = {}
            for t in tasks:
                s = t.get("status", "Pending")
                status_counts[s] = status_counts.get(s, 0) + 1
            fig2 = px.pie(
                values=list(status_counts.values()),
                names=list(status_counts.keys()),
                color=list(status_counts.keys()),
                color_discrete_map={"Pending": "#e74c3c", "In Progress": "#3498db", "Done": "#2ecc71"},
                hole=0.4,
            )
            fig2.update_layout(margin=dict(t=20, b=20, l=20, r=20))
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No tasks yet.")

    st.divider()

    # ── AI Assistant (embedded) ───────────────────────────────────────────────
    st.subheader("🤖 AI Assistant")

    # Initialize chat state
    if "dash_chat_messages" not in st.session_state:
        st.session_state.dash_chat_messages = [
            {"role": "assistant", "content": f"Hey {user}! I'm your AI assistant. Ask me to plan your day, schedule meetings, manage tasks, or anything else."}
        ]

    # Expandable chat — shows last few messages in compact view, full on expand
    if "dash_chat_expanded" not in st.session_state:
        st.session_state.dash_chat_expanded = False

    # Display chat messages
    chat_container = st.container(height=400 if st.session_state.dash_chat_expanded else 200)
    with chat_container:
        for msg in st.session_state.dash_chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if "actions" in msg and msg["actions"]:
                    with st.expander("🔧 Actions taken"):
                        for action in msg["actions"]:
                            st.code(action, language="text")

    # Chat input bar
    if prompt := st.chat_input("Ask me anything — plan my day, schedule meetings, show priorities, replan my week..."):
        st.session_state.dash_chat_expanded = True
        st.session_state.dash_chat_messages.append({"role": "user", "content": prompt})

        with chat_container:
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        history_for_api = [
                            {"role": m["role"], "content": m["content"]}
                            for m in st.session_state.dash_chat_messages[:-1]
                            if m["role"] in ("user", "assistant")
                        ]
                        result = api_post("/chat/", {"message": prompt, "user": user, "history": history_for_api})

                        if isinstance(result, dict) and "reply" in result:
                            reply = result["reply"]
                            actions = result.get("actions_taken", [])
                            st.markdown(reply)
                            if actions:
                                with st.expander("🔧 Actions taken"):
                                    for action in actions:
                                        st.code(str(action), language="text")
                            st.session_state.dash_chat_messages.append({
                                "role": "assistant",
                                "content": reply,
                                "actions": [str(a) for a in actions] if actions else [],
                            })
                        else:
                            error_msg = f"Unexpected response: {result}"
                            st.error(error_msg)
                            st.session_state.dash_chat_messages.append({"role": "assistant", "content": f"❌ {error_msg}"})
                    except Exception as e:
                        error_msg = f"Error: {e}"
                        st.error(error_msg)
                        st.session_state.dash_chat_messages.append({"role": "assistant", "content": f"❌ {error_msg}"})

        st.rerun()

    # Clear chat button
    col_clear, _ = st.columns([1, 5])
    with col_clear:
        if st.button("🗑️ Clear Chat"):
            st.session_state.dash_chat_messages = [
                {"role": "assistant", "content": f"Hey {user}! Fresh start. What can I help with?"}
            ]
            st.session_state.dash_chat_expanded = False
            st.rerun()

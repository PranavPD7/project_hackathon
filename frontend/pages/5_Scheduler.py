"""
Page 5 — Scheduler: reprioritize, emergency override, deadline risks, schedule suggestions
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_get, api_post, fmt_date, setup_sidebar

st.set_page_config(page_title="Scheduler", page_icon="📅", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()
if st.session_state.get("mode") != "Manager":
    st.error("This page is only available in Manager mode.")
    st.stop()

setup_sidebar()

st.title("📅 Scheduling & Orchestration Engine")
st.markdown("Dynamic weighted priority scheduling with emergency override capabilities.")
st.markdown("---")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🔄 Reprioritize",
    "🚨 Emergency Override",
    "♻️ Post-Emergency Recovery",
    "⚠️ Deadline Risks",
    "📆 Schedule Suggestions",
])

# ── Tab 1: Reprioritize ───────────────────────────────────────────────────────
with tab1:
    st.subheader("🔄 Reprioritize All Tasks")
    st.markdown("""
    **Priority Score Formula:**
    ```
    Score = 0.35 × Urgency + 0.25 × Deadline Proximity + 0.25 × Business Impact + 0.15 × Dependency Weight
    ```
    """)
    if st.button("▶️ Run Reprioritization", type="primary"):
        with st.spinner("Computing priority scores..."):
            result = api_post("/scheduler/reprioritize", {})
        if result:
            ranked = result.get("ranked_tasks", [])
            st.success(f"Reprioritized {result.get('count', 0)} tasks.")
            if ranked:
                df = pd.DataFrame([{
                    "Task": t["title"],
                    "Owner": t.get("owner") or "—",
                    "Priority": t.get("priority"),
                    "Score": t.get("priority_score"),
                    "Deadline": fmt_date(t.get("deadline")),
                    "Status": t.get("status"),
                } for t in ranked])

                fig = px.bar(
                    df.head(15),
                    x="Score",
                    y="Task",
                    orientation="h",
                    color="Priority",
                    color_discrete_map={"Critical": "#e74c3c", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#2ecc71"},
                    title="Task Priority Scores",
                )
                fig.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(fig, use_container_width=True)
                st.dataframe(df, use_container_width=True)

# ── Tab 2: Emergency Override ─────────────────────────────────────────────────
with tab2:
    st.subheader("🚨 Emergency Override")
    st.error("⚠️ This will set critical tasks to maximum priority score (1.0) and cancel existing schedules.")
    with st.form("emergency_form"):
        reason = st.text_area("Override Reason *", placeholder="e.g. Production deployment failing — all hands on deck")
        task_ids_raw = st.text_area(
            "Specific Task IDs (optional — one per line)",
            placeholder="Leave blank to affect all Critical tasks",
        )
        override_submitted = st.form_submit_button("🚨 Trigger Emergency Override", type="primary")

    if override_submitted:
        if not reason:
            st.error("Reason is required.")
        else:
            task_ids = [tid.strip() for tid in task_ids_raw.strip().splitlines() if tid.strip()] if task_ids_raw.strip() else None
            with st.spinner("Triggering emergency override..."):
                result = api_post("/scheduler/emergency-override", {
                    "reason": reason,
                    "affected_task_ids": task_ids,
                })
            if result:
                st.success(f"Emergency override triggered! {len(result.get('overridden_task_ids', []))} task(s) affected.")
                st.json(result)

# ── Tab 3: Post-Emergency Recovery ───────────────────────────────────────────
with tab3:
    st.subheader("♻️ Post-Emergency Recovery")
    st.success(
        "Run this after an emergency is resolved. One call will: mark tasks Done, "
        "clean up overridden slots, recompute all scores, and rebuild the schedule."
    )

    # load open tasks to let user pick which ones are resolved
    tasks = api_get("/tasks/", params={"status_filter": "In Progress"}) or []
    all_open = api_get("/tasks/") or []
    critical_tasks = [t for t in all_open if t.get("priority") in ("Critical", "High") and t.get("status") != "Done"]

    if not critical_tasks:
        st.info("No critical/high tasks currently open.")
    else:
        task_options = {f"{t['title'][:60]} ({t['id'][:8]})": t["id"] for t in critical_tasks}
        selected_labels = st.multiselect(
            "Select tasks that are now RESOLVED (will be marked Done)",
            options=list(task_options.keys()),
        )
        top_n_recovery = st.slider("Rebuild schedule for top-N tasks", 1, 20, 5, key="recovery_top_n")

        if st.button("♻️ Run Recovery", type="primary"):
            if not selected_labels:
                st.error("Select at least one resolved task.")
            else:
                resolved_ids = [task_options[label] for label in selected_labels]
                with st.spinner("Running post-emergency recovery..."):
                    result = api_post("/scheduler/post-emergency-recovery", {
                        "resolved_task_ids": resolved_ids,
                        "top_n": top_n_recovery,
                    })
                if result:
                    st.success("✅ Recovery complete!")

                    col1, col2, col3 = st.columns(3)
                    col1.metric("Tasks Marked Done", len(result.get("resolved_tasks", [])))
                    col2.metric("Schedule Slots Cleaned", result.get("cleaned_slots", 0))
                    col3.metric("Deadline Risks Found", len(result.get("deadline_risks", [])))

                    st.markdown("### 📆 Rebuilt Schedule")
                    new_sched = result.get("new_schedule", [])
                    if new_sched:
                        import pandas as pd
                        df = pd.DataFrame([{
                            "Task": s["title"],
                            "Owner": s.get("owner") or "—",
                            "Priority": s.get("priority"),
                            "Score": s.get("priority_score"),
                            "Suggested Start": fmt_date(s.get("suggested_start")),
                            "Suggested End": fmt_date(s.get("suggested_end")),
                        } for s in new_sched])
                        st.dataframe(df, use_container_width=True)

                    if result.get("deadline_risks"):
                        st.warning("⚠️ These tasks are still at deadline risk:")
                        for t in result["deadline_risks"]:
                            st.warning(f"**{t['title']}** | Owner: {t.get('owner','—')} | Deadline: {fmt_date(t.get('deadline'))}")

# ── Tab 4: Deadline Risks ─────────────────────────────────────────────────────
with tab4:
    st.subheader("⚠️ Deadline Risk Detection")
    if st.button("🔍 Scan for Deadline Risks", type="primary"):
        with st.spinner("Scanning..."):
            result = api_get("/scheduler/deadline-risks")
        if result:
            at_risk = result.get("at_risk_tasks", [])
            if not at_risk:
                st.success("No tasks at deadline risk! All on track. ✅")
            else:
                st.warning(f"⚠️ {len(at_risk)} task(s) at risk!")
                df = pd.DataFrame([{
                    "Task": t["title"],
                    "Owner": t.get("owner") or "—",
                    "Deadline": fmt_date(t.get("deadline")),
                    "Deadline Risk": f"{t.get('deadline_proximity', 0):.0%}",
                    "Priority Score": t.get("priority_score"),
                } for t in at_risk])
                st.dataframe(df, use_container_width=True)

    st.markdown("---")
    st.subheader("🔁 Escalate Recurring Blockers")
    if st.button("🔍 Check for Recurring Blockers"):
        with st.spinner("Checking..."):
            result = api_get("/scheduler/escalations")
        if result:
            escalated = result.get("escalated_blockers", [])
            if not escalated:
                st.success("No recurring blockers detected.")
            else:
                st.error(f"🚨 {len(escalated)} recurring blocker(s) escalated!")
                for b in escalated:
                    st.warning(
                        f"**{b['description'][:80]}** | Severity: {b['severity']} | "
                        f"Recurrence: {b['recurrence_count']}x"
                    )

# ── Tab 5: Schedule Suggestions ───────────────────────────────────────────────
with tab5:
    st.subheader("📆 Schedule Suggestions")
    top_n = st.slider("Number of tasks to schedule", min_value=1, max_value=20, value=5)
    if st.button("📆 Generate Schedule", type="primary"):
        with st.spinner("Generating schedule..."):
            result = api_get("/scheduler/suggest-schedule", params={"top_n": top_n})
        if result:
            suggestions = result.get("schedule_suggestions", [])
            if not suggestions:
                st.info("No open tasks to schedule.")
            else:
                st.success(f"Schedule generated for {len(suggestions)} tasks.")
                df = pd.DataFrame([{
                    "Task": s["title"],
                    "Owner": s.get("owner") or "—",
                    "Priority": s.get("priority"),
                    "Score": s.get("priority_score"),
                    "Suggested Start": fmt_date(s.get("suggested_start")),
                    "Suggested End": fmt_date(s.get("suggested_end")),
                } for s in suggestions])
                st.dataframe(df, use_container_width=True)

                # Gantt-style visualization
                gantt_data = []
                for s in suggestions:
                    if s.get("suggested_start") and s.get("suggested_end"):
                        gantt_data.append({
                            "Task": s["title"][:40],
                            "Start": s["suggested_start"],
                            "Finish": s["suggested_end"],
                            "Priority": s.get("priority", "Medium"),
                        })
                if gantt_data:
                    fig = px.timeline(
                        pd.DataFrame(gantt_data),
                        x_start="Start",
                        x_end="Finish",
                        y="Task",
                        color="Priority",
                        color_discrete_map={"Critical": "#e74c3c", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#2ecc71"},
                        title="Suggested Task Schedule",
                    )
                    fig.update_yaxes(autorange="reversed")
                    st.plotly_chart(fig, use_container_width=True)

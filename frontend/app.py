"""
Main Streamlit app — Login + Mode Selection entry point
"""
import streamlit as st

st.set_page_config(
    page_title="AI Workflow Orchestration Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Hide Streamlit's auto-generated page navigation ───────────────────────────
hide_pages_css = """
<style>
[data-testid="stSidebarNav"] {display: none;}
</style>
"""
st.markdown(hide_pages_css, unsafe_allow_html=True)


# ── Handle Google OAuth callback (code in URL from redirect) ──────────────────
query_params = st.query_params
if "code" in query_params and not st.session_state.get("_oauth_handled"):
    import requests
    code = query_params["code"]
    try:
        resp = requests.get(
            "http://localhost:8000/calendar/callback",
            params={"code": code},
            timeout=15,
        )
        if resp.status_code == 200:
            st.session_state["_oauth_handled"] = True
            st.session_state["google_calendar_connected"] = True
            st.query_params.clear()
            st.toast("✅ Google Calendar connected!", icon="📆")
        else:
            st.error(f"OAuth failed: {resp.text}")
    except Exception as e:
        st.error(f"OAuth error: {e}")


def logout():
    """Clear session and force re-login."""
    for key in ["logged_in", "username", "mode"]:
        st.session_state.pop(key, None)


# ── If already logged in, show mode-appropriate sidebar ───────────────────────
if st.session_state.get("logged_in"):
    user = st.session_state["username"]
    mode = st.session_state["mode"]

    # Sidebar header
    st.sidebar.title(f"{'👔' if mode == 'Manager' else '👤'} {user}")
    st.sidebar.caption(f"Mode: **{mode}**")
    st.sidebar.markdown("---")

    # Mode-aware navigation using page_link
    st.sidebar.markdown("### 📂 Navigation")
    if mode == "Manager":
        st.sidebar.page_link("app.py", label="🏠 Home")
        st.sidebar.page_link("pages/1_Dashboard.py", label="📊 Team Dashboard")
        st.sidebar.page_link("pages/2_Ingest_Meeting.py", label="📝 Ingest Meeting")
        st.sidebar.page_link("pages/3_Tasks.py", label="✅ Tasks (Team)")
        st.sidebar.page_link("pages/4_Blockers.py", label="🚧 Blockers")
        st.sidebar.page_link("pages/5_Scheduler.py", label="📅 Scheduler")
        st.sidebar.page_link("pages/7_Follow_Ups.py", label="🔔 Follow-Ups")
        st.sidebar.page_link("pages/10_Calendar.py", label="📆 Calendar")
        st.sidebar.page_link("pages/9_AI_Assistant.py", label="🤖 AI Assistant")
    else:
        st.sidebar.page_link("app.py", label="🏠 Home")
        st.sidebar.page_link("pages/1_Dashboard.py", label="📊 My Dashboard")
        st.sidebar.page_link("pages/3_Tasks.py", label="✅ My Tasks")
        st.sidebar.page_link("pages/10_Calendar.py", label="📆 Calendar")
        st.sidebar.page_link("pages/9_AI_Assistant.py", label="🤖 AI Assistant")

    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**Backend:** `http://localhost:8000`")
    st.sidebar.markdown("[📖 API Docs](http://localhost:8000/docs)")
    if st.sidebar.button("🚪 Logout"):
        logout()
        st.rerun()

    # ── Home page for logged-in users ─────────────────────────────────────────
    st.title(f"Welcome back, {user}! 👋")

    if mode == "Manager":
        st.markdown(
            "> **Manager Mode** — Full team oversight: ingest meetings, manage all tasks, "
            "monitor blockers, run scheduling algorithms, and search organizational memory."
        )
        st.markdown("---")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.info("**📝 Ingest Meeting**\nUpload transcripts — AI extracts tasks, blockers, risks automatically.")
        with col2:
            st.success("**✅ Tasks**\nAll team action items sorted by AI priority score.")
        with col3:
            st.warning("**📅 Scheduler**\nReprioritize, emergency overrides, deadline alerts, schedule suggestions.")
        with col4:
            st.error("**🧠 Memory**\nSemantic search over all transcripts — find recurring issues instantly.")
    else:
        st.markdown(
            "> **User Mode** — Your personal command center: see your tasks, plan your day, "
            "chat with AI to manage work, and stay on top of deadlines."
        )
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.info("**📊 My Dashboard**\nYour tasks, status metrics, and AI-generated daily/weekly plans.")
        with col2:
            st.success("**🤖 AI Assistant**\nChat to manage tasks — mark done, create, assign, flag, plan your day.")
        with col3:
            st.warning("**📅 My Schedule**\nAI-powered time-blocked schedules tailored to your workload.")

# ── Login Screen ──────────────────────────────────────────────────────────────
else:
    st.markdown("<div style='text-align:center; padding-top:40px;'>", unsafe_allow_html=True)
    st.title("🤖 AI Workflow Orchestration Assistant")
    st.markdown(
        "> *Transforms meeting conversations into dynamically prioritized operational workflows "
        "using contextual memory, semantic retrieval, and adaptive scheduling intelligence.*"
    )
    st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("---")

    # Login form
    col_l, col_form, col_r = st.columns([1, 2, 1])
    with col_form:
        st.subheader("🔐 Sign In")
        with st.form("login_form"):
            mode = st.radio(
                "Select Mode",
                ["👤 User", "👔 Manager"],
                horizontal=True,
                help="**User mode**: Personal tasks, AI assistant, daily planner. "
                     "**Manager mode**: Full team oversight — meetings, all tasks, scheduler, memory.",
            )
            is_manager = "Manager" in mode
            if is_manager:
                username = "Manager"
                st.info("Signing in as **Manager** (team admin)")
            else:
                username = st.text_input("Your Name", placeholder="e.g. Pranav, Sarah, Mike")

            submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if submitted:
                if not is_manager and not username.strip():
                    st.error("Please enter your name.")
                else:
                    st.session_state["logged_in"] = True
                    st.session_state["username"] = username.strip() if not is_manager else "Manager"
                    st.session_state["mode"] = "Manager" if is_manager else "User"
                    st.rerun()

        st.markdown("---")
        st.caption("No password required — this is a team productivity tool. Your name identifies your tasks and preferences.")

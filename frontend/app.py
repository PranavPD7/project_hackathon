"""
Main Streamlit app — entry point with navigation
"""
import streamlit as st

st.set_page_config(
    page_title="AI Workflow Orchestration Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar navigation ────────────────────────────────────────────────────────
st.sidebar.title("🤖 AI Workflow Assistant")
st.sidebar.markdown("---")

pages = {
    "📊 Dashboard": "pages/1_Dashboard.py",
    "📝 Ingest Meeting": "pages/2_Ingest_Meeting.py",
    "✅ Tasks": "pages/3_Tasks.py",
    "🚧 Blockers": "pages/4_Blockers.py",
    "📅 Scheduler": "pages/5_Scheduler.py",
    "🧠 Memory Search": "pages/6_Memory_Search.py",
    "🔔 Follow-Ups": "pages/7_Follow_Ups.py",
}

st.sidebar.markdown("### Navigation")
for label in pages:
    st.sidebar.markdown(f"- {label}")

st.sidebar.markdown("---")
st.sidebar.markdown("**Backend:** `http://localhost:8000`")
st.sidebar.markdown("[📖 API Docs](http://localhost:8000/docs)")

# ── Home page content ─────────────────────────────────────────────────────────
st.title("🤖 AI Workflow Orchestration Assistant")
st.markdown(
    """
    > *Transforms meeting conversations into dynamically prioritized operational workflows
    using contextual memory, semantic retrieval, and adaptive scheduling intelligence.*
    """
)

st.markdown("---")

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.info("**📝 Ingest Meeting**\nUpload a transcript or pull from Teams — the AI pipeline extracts tasks, blockers, and risks automatically.")
with col2:
    st.success("**✅ Tasks**\nView and update all extracted action items, sorted by AI-computed priority score.")
with col3:
    st.warning("**📅 Scheduler**\nDynamic reprioritization, emergency overrides, deadline risk alerts, and schedule suggestions.")
with col4:
    st.error("**🧠 Memory**\nSemantic search over all historical transcripts using pgvector — find recurring issues instantly.")

st.markdown("---")
st.markdown("### Quick Start")
st.markdown("""
1. Go to **📝 Ingest Meeting** and paste a transcript (or enter a Teams meeting ID)
2. The AI pipeline automatically extracts tasks, blockers, and risk level
3. View prioritized tasks in **✅ Tasks**
4. Run **📅 Scheduler → Reprioritize** to recompute scores
5. Search historical context in **🧠 Memory Search**
""")

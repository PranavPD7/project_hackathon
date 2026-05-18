"""
Page 6 — Memory Search: semantic search over pgvector transcript embeddings
"""
import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from frontend.utils import api_post, api_get, fmt_date, setup_sidebar

st.set_page_config(page_title="Memory Search", page_icon="🧠", layout="wide")

if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()

st.title("🧠 Semantic Memory Search")
st.markdown(
    "Search across all historical meeting transcripts using AI embeddings + pgvector. "
    "Find recurring issues, past decisions, and relevant context instantly."
)
st.markdown("---")

tab1, tab2 = st.tabs(["🔍 Semantic Search", "🔁 Recurring Blocker Detector"])

# ── Tab 1: Semantic Search ────────────────────────────────────────────────────
with tab1:
    query = st.text_input(
        "Search Query",
        placeholder="e.g. deployment failure, staging mismatch, production incident...",
    )
    top_k = st.slider("Number of results", min_value=1, max_value=20, value=5)

    if st.button("🔍 Search Memory", type="primary"):
        if not query:
            st.error("Enter a search query.")
        else:
            with st.spinner("Searching semantic memory..."):
                result = api_post("/memory/search", {"query": query, "top_k": top_k})
            if result:
                results = result.get("results", [])
                if not results:
                    st.info("No similar content found in memory.")
                else:
                    st.success(f"Found {len(results)} similar chunk(s).")
                    for i, r in enumerate(results):
                        similarity_pct = f"{r['similarity'] * 100:.1f}%"
                        with st.expander(
                            f"#{i+1} — {r.get('meeting_title', 'Unknown Meeting')} "
                            f"| {fmt_date(r.get('meeting_date'))} | Similarity: {similarity_pct}"
                        ):
                            st.markdown(f"**Meeting:** {r.get('meeting_title')}")
                            st.markdown(f"**Date:** {fmt_date(r.get('meeting_date'))}")
                            st.markdown(f"**Similarity Score:** `{r['similarity']}`")
                            if r.get("topic_tag"):
                                st.markdown(f"**Topic Tag:** `{r['topic_tag']}`")
                            st.markdown("**Relevant Excerpt:**")
                            st.markdown(f"> {r['chunk_text']}")

# ── Tab 2: Recurring Blocker Detector ────────────────────────────────────────
with tab2:
    st.markdown(
        "Detect if a new blocker has occurred before using semantic similarity. "
        "Threshold 0.80+ = likely recurring issue."
    )
    blocker_query = st.text_area(
        "Describe the current blocker",
        placeholder="e.g. Production deployment failing due to environment config mismatch",
    )
    threshold = st.slider("Similarity Threshold", min_value=0.5, max_value=1.0, value=0.80, step=0.05)

    if st.button("🔁 Check for Recurring Pattern", type="primary"):
        if not blocker_query:
            st.error("Describe the blocker first.")
        else:
            with st.spinner("Checking historical memory..."):
                result = api_post(
                    "/memory/recurring-blockers",
                    {},
                    # using query params for this endpoint
                )
                # call with query params directly
                import requests, os
                backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
                r = requests.post(
                    f"{backend_url}/memory/recurring-blockers",
                    params={"query": blocker_query, "threshold": threshold},
                    timeout=30,
                )
                result = r.json() if r.ok else None

            if result:
                similar = result.get("similar_blockers", [])
                if not similar:
                    st.success("✅ No similar historical blockers found — this appears to be a new issue.")
                else:
                    st.error(f"🔁 RECURRING ISSUE DETECTED — {len(similar)} similar past instance(s) found!")
                    for r_item in similar:
                        with st.expander(
                            f"Meeting: {r_item.get('meeting_title')} | Similarity: {r_item['similarity'] * 100:.1f}%"
                        ):
                            st.markdown(f"> {r_item['chunk_text']}")

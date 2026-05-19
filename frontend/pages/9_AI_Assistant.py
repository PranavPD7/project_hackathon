"""
AI Assistant Chatbot — Conversational task management.
Talks to POST /chat endpoint which can execute actions (mark done, assign, create, etc.)
"""
import streamlit as st
from utils import api_post, setup_sidebar

st.set_page_config(page_title="AI Assistant", page_icon="🤖", layout="wide")

# ── Auth check ────────────────────────────────────────────────────────────────────────────
if not st.session_state.get("logged_in"):
    st.warning("Please sign in from the home page first.")
    st.stop()

setup_sidebar()
user = st.session_state["username"]
mode = st.session_state["mode"]

st.title("🤖 AI Task Assistant")
st.caption(f"Chatting as **{user}** | Mode: {mode}")

# ── Sidebar help ──────────────────────────────────────────────────────────────
st.sidebar.divider()
st.sidebar.markdown("""
**What I can do:**
- ✅ Mark tasks as done
- 📝 Create new tasks
- 🎯 Set priority for tasks
- 👤 Assign/reassign tasks
- 🚩 Flag tasks for attention
- 🔓 Resolve blockers
- 📊 Show your status
- 📅 Help plan your day

**Try saying:**
- "Mark the API docs task as done"
- "Create a task: Review PR for auth module"
- "What are my top priorities?"
- "Flag the database migration task"
""")

# ── Chat History ─────────────────────────────────────────────────────────────
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = [
        {"role": "assistant", "content": f"Hey {user}! 👋 I'm your AI task assistant. Ask me to manage your tasks, plan your day, or just check in on your workload. What can I help with?"}
    ]

# Display history
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "actions" in msg and msg["actions"]:
            with st.expander("🔧 Actions taken"):
                for action in msg["actions"]:
                    st.code(action, language="text")

# ── Chat Input ───────────────────────────────────────────────────────────────
if prompt := st.chat_input("Type a message... (e.g., 'What are my top tasks?')"):
    # Add user message
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call backend
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                # Send conversation history for multi-turn context
                history_for_api = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.chat_messages[:-1]  # exclude the message we just appended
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

                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": reply,
                        "actions": [str(a) for a in actions] if actions else [],
                    })
                else:
                    error_msg = f"Unexpected response: {result}"
                    st.error(error_msg)
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": f"❌ {error_msg}",
                    })
            except Exception as e:
                error_msg = f"Error: {e}"
                st.error(error_msg)
                st.session_state.chat_messages.append({
                    "role": "assistant",
                    "content": f"❌ {error_msg}",
                })

# ── Clear Chat ───────────────────────────────────────────────────────────────
if st.sidebar.button("🗑️ Clear Chat"):
    st.session_state.chat_messages = [
        {"role": "assistant", "content": f"Hey {user}! 👋 Fresh start. What can I help you with?"}
    ]
    st.rerun()

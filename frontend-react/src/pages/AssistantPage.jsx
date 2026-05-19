import { useRef, useState } from "react";
import { api, safeError } from "../lib/api";

export default function AssistantPage({ context }) {
  const { user } = context;
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: `Hey ${user.username}! I'm your AI task assistant. Ask me to manage tasks, plan your schedule, or coordinate work across Google Calendar and Teams.`,
    },
  ]);
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const chatEndRef = useRef(null);

  const scrollToBottom = () => {
    setTimeout(() => chatEndRef.current?.scrollIntoView({ behavior: "smooth" }), 100);
  };

  const send = async () => {
    if (!prompt.trim()) return;

    const userMsg = { role: "user", content: prompt };
    const history = [...messages, userMsg].map(m => ({ role: m.role, content: m.content }));
    setMessages(prev => [...prev, userMsg]);
    setPrompt("");
    setLoading(true);
    scrollToBottom();

    try {
      const response = await api.post("/chat", {
        message: prompt,
        user: user.username,
        history: history.slice(-20),
      });

      const reply = response.data?.reply || "No response received.";
      const actions = response.data?.actions_taken || [];
      const pipeline = response.data?.pipeline || null;

      setMessages(prev => [...prev, { role: "assistant", content: reply, actions, pipeline }]);
    } catch (error) {
      setMessages(prev => [
        ...prev,
        { role: "assistant", content: `Error: ${safeError(error, "Assistant call failed")}` },
      ]);
    } finally {
      setLoading(false);
      scrollToBottom();
    }
  };

  return (
    <section className="stack">
      <section className="hero-panel hero-panel-compact">
        <div>
          <div className="eyebrow-row">
            <span className="eyebrow-chip">AI Assistant</span>
            <span className="eyebrow-chip eyebrow-chip-muted">Agentic RAG</span>
          </div>
          <h3 className="hero-title">
            Your intelligent task & schedule co-pilot.
          </h3>
          <p className="hero-copy">
            Plan your day, manage tasks, schedule meetings on Google or Teams, and get insights from meeting history — all through natural conversation.
          </p>
        </div>
      </section>

      <article className="panel" style={{ minHeight: "55vh", maxHeight: "65vh", overflowY: "auto", display: "flex", flexDirection: "column", gap: 12 }}>
        {messages.map((message, index) => (
          <div
            key={index}
            className={message.role === "assistant" ? "panel" : "msg-info"}
            style={{ padding: 14, margin: 0 }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
              <strong style={{ textTransform: "capitalize", color: message.role === "assistant" ? "var(--gold-strong)" : "var(--mint)" }}>
                {message.role === "assistant" ? "MeetingIQ" : user.username}
              </strong>
              {message.pipeline && (
                <span className="invite-tag" style={{ fontSize: 10 }}>
                  {message.pipeline.classification} • {message.pipeline.retrieval_used ? "RAG" : "direct"}
                </span>
              )}
            </div>
            <p style={{ marginBottom: 0, whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{message.content}</p>
            {Array.isArray(message.actions) && message.actions.length > 0 && (
              <div style={{ marginTop: 10 }}>
                <p style={{ margin: "0 0 6px", fontSize: 12, color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.1em" }}>Actions executed</p>
                {message.actions.map((a, i) => (
                  <div key={i} className={`msg-${a.success ? "ok" : "error"}`} style={{ marginBottom: 4, padding: "6px 10px", fontSize: 13 }}>
                    {a.success ? "✓" : "✗"} {a.action}
                    {a.title && ` — ${a.title}`}
                    {a.task && ` — ${a.task}`}
                    {a.error && ` — ${a.error}`}
                    {a.provider && ` (${a.provider})`}
                    {a.meet_link && (
                      <a href={a.meet_link} target="_blank" rel="noreferrer" style={{ marginLeft: 8, color: "var(--gold-strong)" }}>Join link</a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="panel" style={{ padding: 14, margin: 0 }}>
            <strong style={{ color: "var(--gold-strong)" }}>MeetingIQ</strong>
            <p style={{ marginBottom: 0, color: "var(--muted)" }}>Thinking...</p>
          </div>
        )}
        <div ref={chatEndRef} />
      </article>

      <article className="panel">
        <div className="row" style={{ gridTemplateColumns: "1fr auto" }}>
          <input
            placeholder="Ask me to plan your day, schedule a meeting, manage tasks..."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
          />
          <button className="solid-btn" onClick={send} disabled={loading}>
            {loading ? "Thinking..." : "Send"}
          </button>
        </div>
      </article>
    </section>
  );
}

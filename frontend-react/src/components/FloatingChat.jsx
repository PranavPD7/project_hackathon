import { useRef, useState } from "react";
import { MessageSquare, X, Send, Trash2 } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { api, safeError } from "../lib/api";

export default function FloatingChat({ user }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: "assistant", content: `Hey ${user.username}! I'm **Dosta**, your AI workflow assistant. Ask me to plan your day, schedule meetings, manage tasks, or anything else.` },
  ]);
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);

  const scroll = () => setTimeout(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), 80);

  const send = async () => {
    if (!prompt.trim() || loading) return;
    const userMsg = { role: "user", content: prompt };
    const history = [...messages, userMsg].map(m => ({ role: m.role, content: m.content }));
    setMessages(prev => [...prev, userMsg]);
    setPrompt("");
    setLoading(true);
    scroll();
    try {
      const res = await api.post("/chat", { message: prompt, user: user.username, email: user.email || "", history: history.slice(-20) });
      const reply = res.data?.reply || "No response.";
      const actions = res.data?.actions_taken || [];
      const pipeline = res.data?.pipeline || null;
      setMessages(prev => [...prev, { role: "assistant", content: reply, actions, pipeline }]);
    } catch (err) {
      setMessages(prev => [...prev, { role: "assistant", content: `Error: ${safeError(err)}` }]);
    } finally {
      setLoading(false);
      scroll();
    }
  };

  const clear = () => {
    setMessages([{ role: "assistant", content: `Hey ${user.username}! Fresh start. What can I help with?` }]);
  };

  return (
    <>
      {/* Floating toggle button */}
      <button className="fab-chat" onClick={() => setOpen(o => !o)} title="Dosta AI">
        {open ? <X size={22} /> : <MessageSquare size={22} />}
      </button>

      {/* Chat drawer */}
      {open && (
        <aside className="chat-drawer">
          <header className="chat-drawer-header">
            <div>
              <strong>Dosta</strong>
              <span>AI Workflow Assistant · {user.mode} mode</span>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="ghost-btn chat-header-btn" onClick={clear} title="Clear"><Trash2 size={14} /></button>
              <button className="ghost-btn chat-header-btn" onClick={() => setOpen(false)} title="Close"><X size={14} /></button>
            </div>
          </header>

          <div className="chat-drawer-body">
            {messages.map((m, i) => (
              <div key={i} className={`chat-bubble chat-bubble-${m.role}`}>
                <p className="chat-bubble-sender">{m.role === "assistant" ? "Dosta" : user.username}</p>
                <div className="chat-bubble-text chat-md">
                  <ReactMarkdown
                    components={{
                      a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
                    }}
                  >{m.content}</ReactMarkdown>
                </div>
                {Array.isArray(m.actions) && m.actions.length > 0 && (
                  <div className="chat-actions">
                    {m.actions
                      .filter(a => {
                        if (!a.success && a.error) {
                          const e = a.error.toLowerCase();
                          if (e.includes("erroritemnotfound") || e.includes("time conflict") || e.includes("duplicate") || e.includes("already exists")) return false;
                        }
                        return true;
                      })
                      .map((a, j) => {
                        const labels = {
                          schedule_meeting: "Meeting scheduled",
                          cancel_meeting: "Meeting cancelled",
                          focus_block: "Focus block created",
                          mark_done: "Task marked done",
                          update_task: "Task updated",
                          create_task: "Task created",
                          resolve_blocker: "Blocker resolved",
                          smart_replan: "Schedule replanned",
                          reschedule_meeting: "Meeting rescheduled",
                          add_contact: "Contact saved",
                        };
                        const label = a.success
                          ? (labels[a.action] || a.action)
                          : `Failed: ${a.error || a.action}`;
                        const detail = a.title || a.task || "";
                        return (
                          <div key={j} className={`msg-${a.success ? "ok" : "error"}`} style={{ padding: "5px 10px", fontSize: 12, marginBottom: 3, borderRadius: 8 }}>
                            {a.success ? "✓" : "✗"} {label}{detail ? ` — ${detail}` : ""}{a.provider ? ` (${a.provider})` : ""}
                            {a.meet_link && <a href={a.meet_link} target="_blank" rel="noreferrer" style={{ marginLeft: 6, color: "var(--gold-strong)", fontSize: 12 }}>Join</a>}
                          </div>
                        );
                      })}
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <div className="chat-bubble chat-bubble-assistant">
                <p className="chat-bubble-sender">Dosta</p>
                <p className="chat-bubble-text" style={{ color: "var(--muted)" }}>Thinking...</p>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <div className="chat-drawer-input">
            <input
              placeholder="Ask Dosta anything..."
              value={prompt}
              onChange={e => setPrompt(e.target.value)}
              onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
            />
            <button className="solid-btn" onClick={send} disabled={loading} style={{ padding: "10px 14px" }}>
              <Send size={15} />
            </button>
          </div>
        </aside>
      )}
    </>
  );
}

import { useEffect, useState } from "react";
import { CalendarRange, RefreshCcw, Plus, Target } from "lucide-react";
import { api, formatDate, safeError } from "../lib/api";

export default function TeamsCalendarPage({ context }) {
  const user = context?.user;
  const [status, setStatus] = useState({ connected: false, profile: {} });
  const [events, setEvents] = useState([]);
  const [message, setMessage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [showFocus, setShowFocus] = useState(false);
  const [newEvent, setNewEvent] = useState({
    summary: "", start_time: "", end_time: "", description: "",
    attendees: "", add_meet_link: true,
  });
  const [focusBlock, setFocusBlock] = useState({
    task_title: "", start_time: "", duration_minutes: 120,
  });

  const checkStatus = async () => {
    try {
      const r = await api.get("/teams/status");
      setStatus(r.data);
      if (r.data?.connected && user?.username) {
        localStorage.setItem(`meetingiq_cal_connected_${user.username}`, "1");
      }
    } catch { setStatus({ connected: false, profile: {} }); }
  };

  const loadEvents = async () => {
    setLoading(true);
    try {
      const r = await api.get("/teams/events", { params: { days: 7 } });
      setEvents(r.data?.events || []);
      setMessage({ type: "ok", text: `Loaded ${(r.data?.events || []).length} Teams events.` });
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    } finally { setLoading(false); }
  };

  useEffect(() => {
    checkStatus().then(loadEvents);
  }, []);

  const connect = async () => {
    try {
      const r = await api.get("/teams/auth-url");
      window.open(r.data?.auth_url, "_blank");
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const createEvent = async () => {
    if (!newEvent.summary || !newEvent.start_time || !newEvent.end_time) {
      setMessage({ type: "error", text: "Title, start and end time required." });
      return;
    }
    try {
      const payload = {
        ...newEvent,
        attendees: newEvent.attendees ? newEvent.attendees.split(",").map(s => s.trim()).filter(Boolean) : [],
      };
      await api.post("/teams/events", payload);
      setMessage({ type: "ok", text: "Teams event created!" });
      setNewEvent({ summary: "", start_time: "", end_time: "", description: "", attendees: "", add_meet_link: true });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const createFocusBlock = async () => {
    if (!focusBlock.task_title || !focusBlock.start_time) {
      setMessage({ type: "error", text: "Task title and start time required." });
      return;
    }
    try {
      await api.post("/teams/focus-block", focusBlock);
      setMessage({ type: "ok", text: "Teams focus block created!" });
      setFocusBlock({ task_title: "", start_time: "", duration_minutes: 120 });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const deleteEvent = async (eventId) => {
    try {
      await api.delete(`/teams/events/${encodeURIComponent(eventId)}`);
      setMessage({ type: "ok", text: "Teams event deleted." });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const respondEvent = async (eventId, action) => {
    try {
      await api.post("/teams/events/respond", { event_id: eventId, response: action });
      setMessage({ type: "ok", text: `Event ${action}ed.` });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const profileName = status.profile?.displayName || status.profile?.userPrincipalName || "";

  return (
    <section className="stack">
      <section className="hero-panel hero-panel-compact">
        <div>
          <div className="eyebrow-row">
            <span className="eyebrow-chip">Microsoft Teams</span>
            <span className="eyebrow-chip eyebrow-chip-muted">
              {status.connected ? `Connected — ${profileName}` : "Not connected"}
            </span>
          </div>
          <h3 className="hero-title">
            Manage your Outlook & Teams calendar events.
          </h3>
          <p className="hero-copy">
            Connect your Microsoft account to view, create, and manage Teams meetings with online meeting links.
          </p>
        </div>
      </section>

      <article className="panel stack">
        <div className="section-head">
          <div>
            <h3>Teams connection</h3>
            <p>{status.connected ? `Signed in as ${profileName}` : "Connect your Microsoft account."}</p>
          </div>
        </div>
        <div className="row calendar-connect-row">
          <button className="solid-btn" onClick={connect} disabled={loading}>
            <CalendarRange size={16} />
            {status.connected ? "Reconnect Teams" : "Connect Microsoft Teams"}
          </button>
          <button className="outline-btn" onClick={loadEvents} disabled={loading}>
            <RefreshCcw size={16} /> Refresh
          </button>
          <button className="outline-btn" onClick={() => setShowCreate(!showCreate)}>
            <Plus size={16} /> Create Event
          </button>
          <button className="outline-btn" onClick={() => setShowFocus(!showFocus)}>
            <Target size={16} /> Focus Block
          </button>
        </div>
      </article>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>{message.text}</div>
      )}

      {showCreate && (
        <article className="panel stack">
          <h3>Create Teams Event</h3>
          <div className="row">
            <input placeholder="Event title" value={newEvent.summary}
              onChange={e => setNewEvent(p => ({ ...p, summary: e.target.value }))} />
            <input type="datetime-local" value={newEvent.start_time}
              onChange={e => setNewEvent(p => ({ ...p, start_time: e.target.value }))} />
            <input type="datetime-local" value={newEvent.end_time}
              onChange={e => setNewEvent(p => ({ ...p, end_time: e.target.value }))} />
          </div>
          <textarea placeholder="Description (optional)" value={newEvent.description}
            onChange={e => setNewEvent(p => ({ ...p, description: e.target.value }))} />
          <div className="row">
            <input placeholder="Attendee emails (comma-separated)" value={newEvent.attendees}
              onChange={e => setNewEvent(p => ({ ...p, attendees: e.target.value }))} />
            <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <input type="checkbox" checked={newEvent.add_meet_link}
                onChange={e => setNewEvent(p => ({ ...p, add_meet_link: e.target.checked }))} />
              Add Teams meeting link
            </label>
          </div>
          <button className="solid-btn" onClick={createEvent}>Create Event</button>
        </article>
      )}

      {showFocus && (
        <article className="panel stack">
          <h3>Create Focus Block</h3>
          <div className="row">
            <input placeholder="What to focus on" value={focusBlock.task_title}
              onChange={e => setFocusBlock(p => ({ ...p, task_title: e.target.value }))} />
            <input type="datetime-local" value={focusBlock.start_time}
              onChange={e => setFocusBlock(p => ({ ...p, start_time: e.target.value }))} />
            <input type="number" min={30} max={480} value={focusBlock.duration_minutes}
              onChange={e => setFocusBlock(p => ({ ...p, duration_minutes: Number(e.target.value) }))} />
          </div>
          <button className="solid-btn" onClick={createFocusBlock}>Create Focus Block</button>
        </article>
      )}

      <article className="panel stack">
        <div className="section-head">
          <div>
            <h3>Upcoming Teams events</h3>
            <p>Next 7 days from Outlook/Teams Calendar.</p>
          </div>
        </div>
        {events.length === 0 ? (
          <div className="empty-state">
            <strong>No events loaded</strong>
            <p>Connect Microsoft Teams above to view upcoming events.</p>
          </div>
        ) : (
          <div className="calendar-list">
            {events.map(ev => (
              <article key={ev.event_id} className="calendar-event-card">
                <div className="calendar-event-time">
                  <span>{new Date(ev.start).toLocaleDateString()}</span>
                  <strong>{new Date(ev.start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</strong>
                </div>
                <div className="calendar-event-body">
                  <h4>{ev.summary || "Untitled"}</h4>
                  <p>{formatDate(ev.start)} → {formatDate(ev.end)}</p>
                  <div className="invite-tags">
                    {ev.meet_link && (
                      <a href={ev.meet_link} target="_blank" rel="noreferrer" className="invite-tag invite-tag-gold">
                        Join Teams
                      </a>
                    )}
                    <span className="invite-tag">Teams</span>
                  </div>
                  <div className="row" style={{ gap: "0.5rem", marginTop: "0.75rem" }}>
                    <button className="solid-btn" onClick={() => respondEvent(ev.event_id, "accept")}>Accept</button>
                    <button className="outline-btn" onClick={() => respondEvent(ev.event_id, "tentative")}>Tentative</button>
                    <button className="outline-btn" onClick={() => respondEvent(ev.event_id, "decline")}>Decline</button>
                    <button className="outline-btn" style={{ borderColor: "rgba(255,91,102,0.3)", color: "#ff9ca5" }}
                      onClick={() => deleteEvent(ev.event_id)}>Delete</button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </article>
    </section>
  );
}

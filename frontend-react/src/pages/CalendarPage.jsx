import { useEffect, useState } from "react";
import { CalendarRange, RefreshCcw, Plus, Target } from "lucide-react";
import { api, formatDate, safeError } from "../lib/api";

export default function CalendarPage({ context }) {
  const user = context?.user;
  const [status, setStatus] = useState({ connected: false });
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
      const r = await api.get("/calendar/status");
      setStatus(r.data);
      if (r.data?.connected && user?.username) {
        localStorage.setItem(`meetingiq_cal_connected_${user.username}`, "1");
      }
    } catch { setStatus({ connected: false }); }
  };

  const loadEvents = async () => {
    setLoading(true);
    try {
      const r = await api.get("/calendar/events", { params: { days: 7 } });
      setEvents(r.data?.events || []);
      setMessage({ type: "ok", text: `Loaded ${(r.data?.events || []).length} events.` });
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    } finally { setLoading(false); }
  };

  useEffect(() => {
    checkStatus().then(() => loadEvents());
  }, []);

  const connect = async () => {
    try {
      const r = await api.get("/calendar/auth-url");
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
      await api.post("/calendar/events", payload);
      setMessage({ type: "ok", text: "Event created!" });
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
      await api.post("/calendar/focus-block", focusBlock);
      setMessage({ type: "ok", text: "Focus block created!" });
      setFocusBlock({ task_title: "", start_time: "", duration_minutes: 120 });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  const deleteEvent = async (eventId) => {
    try {
      await api.delete(`/calendar/events/${encodeURIComponent(eventId)}`);
      setMessage({ type: "ok", text: "Event deleted." });
      loadEvents();
    } catch (e) {
      setMessage({ type: "error", text: safeError(e) });
    }
  };

  return (
    <section className="stack">
      <section className="hero-panel hero-panel-compact">
        <div>
          <div className="eyebrow-row">
            <span className="eyebrow-chip">Google Calendar</span>
            <span className="eyebrow-chip eyebrow-chip-muted">
              {status.connected ? "Connected" : "Not connected"}
            </span>
          </div>
          <h3 className="hero-title">
            Manage your Google Calendar events and focus blocks.
          </h3>
          <p className="hero-copy">
            Connect your Google account to view, create, and manage calendar events with Google Meet links.
          </p>
        </div>
      </section>

      <article className="panel stack">
        <div className="section-head">
          <div>
            <h3>Calendar connection</h3>
            <p>{status.connected ? "Google Calendar is connected." : "Connect your Google account."}</p>
          </div>
        </div>
        <div className="row calendar-connect-row">
          <button className="solid-btn" onClick={connect} disabled={loading}>
            <CalendarRange size={16} />
            {status.connected ? "Reconnect Google" : "Connect Google Calendar"}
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
          <h3>Create Event</h3>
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
              Add Google Meet link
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
            <h3>Upcoming events</h3>
            <p>Next 7 days from Google Calendar.</p>
          </div>
        </div>
        {events.length === 0 ? (
          <div className="empty-state">
            <strong>No events loaded</strong>
            <p>Connect Google Calendar above to view upcoming events.</p>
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
                        Join Meet
                      </a>
                    )}
                    <span className="invite-tag">Google</span>
                  </div>
                  <div style={{ marginTop: 8 }}>
                    <button className="outline-btn" onClick={() => deleteEvent(ev.event_id)}>
                      Delete
                    </button>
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

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, safeError } from "../lib/api";

export default function IngestPage({ context }) {
  const user = context?.user;
  const navigate = useNavigate();
  const [tab, setTab] = useState("manual");
  const [message, setMessage] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showConnectModal, setShowConnectModal] = useState(false);
  const [manual, setManual] = useState({
    title: "",
    organizer: "",
    meeting_date: "",
    transcript: "",
  });
  const [teams, setTeams] = useState({
    user_id: "",
    meeting_id: "",
    meeting_title: "",
  });

  useEffect(() => {
    const username = user?.username || "";
    const key = `meetingiq_cal_connected_${username}`;
    if (!localStorage.getItem(key)) {
      setShowConnectModal(true);
    }
  }, [user]);

  const runManual = async () => {
    if (!manual.title || !manual.transcript) {
      setMessage({
        type: "error",
        text: "Meeting title and transcript are required.",
      });
      return;
    }
    setLoading(true);
    setMessage(null);
    try {
      const response = await api.post("/meetings/ingest", {
        ...manual,
        source: "manual",
        meeting_date: `${manual.meeting_date || new Date().toISOString().slice(0, 10)}T00:00:00`,
      });
      setMessage({
        type: "ok",
        text: `Meeting ingested. ID: ${response.data.id}`,
      });
    } catch (error) {
      setMessage({ type: "error", text: safeError(error, "Ingestion failed") });
    } finally {
      setLoading(false);
    }
  };

  const runTeams = async () => {
    if (!teams.user_id || !teams.meeting_id) {
      setMessage({
        type: "error",
        text: "Teams user id and meeting id are required.",
      });
      return;
    }
    setLoading(true);
    setMessage(null);
    try {
      const response = await api.post("/graph/ingest-from-teams", {
        ...teams,
        meeting_title: teams.meeting_title || "Teams Meeting",
      });
      setMessage({
        type: "ok",
        text: `Teams meeting ingested. ID: ${response.data.id}`,
      });
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Teams ingestion failed"),
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="stack">
      {showConnectModal && (
        <div className="modal-overlay">
          <div className="modal-box">
            <h3>Connect a Calendar</h3>
            <p style={{ color: "var(--muted)", margin: "8px 0 20px", fontSize: 14 }}>
              You haven't connected a calendar yet. Connect one to pull meetings automatically.
            </p>
            <div style={{ display: "flex", gap: 12 }}>
              <button className="solid-btn" style={{ flex: 1 }} onClick={() => { setShowConnectModal(false); navigate("/calendar"); }}>
                Google Calendar
              </button>
              <button className="solid-btn" style={{ flex: 1, background: "var(--mint)", color: "var(--bg)" }} onClick={() => { setShowConnectModal(false); navigate("/teams-calendar"); }}>
                Microsoft Teams
              </button>
            </div>
            <button className="ghost-btn" style={{ marginTop: 14, width: "100%" }} onClick={() => setShowConnectModal(false)}>
              Skip for now
            </button>
          </div>
        </div>
      )}

      <div className="tabs">
        <button
          className={tab === "manual" ? "active" : ""}
          onClick={() => setTab("manual")}
        >
          Manual Transcript Upload
        </button>
        <button
          className={tab === "teams" ? "active" : ""}
          onClick={() => setTab("teams")}
        >
          Pull from Microsoft Teams
        </button>
      </div>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      {tab === "manual" && (
        <article className="panel stack">
          <h3>Manual Transcript Upload</h3>
          <div className="row">
            <input
              className="field"
              placeholder="Meeting title"
              value={manual.title}
              onChange={(e) =>
                setManual((prev) => ({ ...prev, title: e.target.value }))
              }
            />
            <input
              className="field"
              placeholder="Organizer"
              value={manual.organizer}
              onChange={(e) =>
                setManual((prev) => ({ ...prev, organizer: e.target.value }))
              }
            />
            <input
              className="field"
              type="date"
              value={manual.meeting_date}
              onChange={(e) =>
                setManual((prev) => ({ ...prev, meeting_date: e.target.value }))
              }
            />
          </div>
          <textarea
            placeholder="Paste transcript..."
            value={manual.transcript}
            onChange={(e) =>
              setManual((prev) => ({ ...prev, transcript: e.target.value }))
            }
          />
          <button className="solid-btn" onClick={runManual} disabled={loading}>
            {loading ? "Running..." : "Run AI Pipeline"}
          </button>
        </article>
      )}

      <article className="panel" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "12px 20px" }}>
        <span style={{ color: "var(--muted)", fontSize: 13 }}>Dev utility — clear all meetings, tasks, blockers, and follow-ups from the database.</span>
        <button
          className="ghost-btn"
          style={{ color: "var(--danger)", borderColor: "var(--danger)", whiteSpace: "nowrap" }}
          onClick={async () => {
            if (!window.confirm("Clear ALL data from the database?")) return;
            try {
              await api.delete("/meetings/clear");
              setMessage({ type: "ok", text: "Database cleared successfully." });
            } catch (e) {
              setMessage({ type: "error", text: safeError(e, "Clear failed") });
            }
          }}
        >
          Clear Database
        </button>
      </article>

      {tab === "teams" && (
        <article className="panel stack">
          <h3>Teams Pull and Ingest</h3>
          <p className="msg-info">
            Requires MS_TENANT_ID, MS_CLIENT_ID and MS_CLIENT_SECRET in backend
            env.
          </p>
          <div className="row">
            <input
              className="field"
              placeholder="Teams user id"
              value={teams.user_id}
              onChange={(e) =>
                setTeams((prev) => ({ ...prev, user_id: e.target.value }))
              }
            />
            <input
              className="field"
              placeholder="Teams meeting id"
              value={teams.meeting_id}
              onChange={(e) =>
                setTeams((prev) => ({ ...prev, meeting_id: e.target.value }))
              }
            />
            <input
              className="field"
              placeholder="Meeting title"
              value={teams.meeting_title}
              onChange={(e) =>
                setTeams((prev) => ({ ...prev, meeting_title: e.target.value }))
              }
            />
          </div>
          <button className="solid-btn" onClick={runTeams} disabled={loading}>
            {loading ? "Pulling..." : "Pull and Ingest"}
          </button>
        </article>
      )}
    </section>
  );
}

import { useState } from "react";
import { api, formatDate, safeError } from "../lib/api";

const tabs = ["reprioritize", "emergency", "recovery", "risks", "schedule"];

export default function SchedulerPage() {
  const [tab, setTab] = useState("reprioritize");
  const [output, setOutput] = useState(null);
  const [message, setMessage] = useState(null);
  const [emergency, setEmergency] = useState({
    reason: "",
    affected_task_ids: "",
    user: "",
    calendar_provider: "",
    meeting_title: "",
    meeting_date: "",
    meeting_start_hour: "",
    meeting_duration: 60,
    meeting_attendees: "",
  });
  const [recovery, setRecovery] = useState({ resolved_task_ids: "", top_n: 5 });
  const [topN, setTopN] = useState(5);

  const run = async (fn) => {
    setMessage(null);
    try {
      const result = await fn();
      setOutput(result.data);
      setMessage({ type: "ok", text: "Operation complete." });
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Scheduler action failed"),
      });
    }
  };

  return (
    <section className="stack">
      <div className="tabs">
        {tabs.map((item) => (
          <button
            key={item}
            className={tab === item ? "active" : ""}
            onClick={() => setTab(item)}
          >
            {item}
          </button>
        ))}
      </div>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      {tab === "reprioritize" && (
        <article className="panel stack">
          <h3>Reprioritize all tasks</h3>
          <button
            className="solid-btn"
            onClick={() => run(() => api.post("/scheduler/reprioritize", {}))}
          >
            Run reprioritization
          </button>
        </article>
      )}

      {tab === "emergency" && (
        <article className="panel stack">
          <h3>Emergency override</h3>
          <input
            placeholder="Affected user (e.g. Pranav)"
            value={emergency.user}
            onChange={(e) =>
              setEmergency((prev) => ({ ...prev, user: e.target.value }))
            }
          />
          <textarea
            placeholder="Reason for emergency"
            value={emergency.reason}
            onChange={(e) =>
              setEmergency((prev) => ({ ...prev, reason: e.target.value }))
            }
          />
          <textarea
            placeholder="Task ids, one per line (optional)"
            value={emergency.affected_task_ids}
            onChange={(e) =>
              setEmergency((prev) => ({
                ...prev,
                affected_task_ids: e.target.value,
              }))
            }
          />
          <div style={{ borderTop: "1px solid rgba(255,255,255,0.08)", paddingTop: 12, marginTop: 4 }}>
            <label style={{ fontSize: 13, opacity: 0.7, marginBottom: 6, display: "block" }}>Emergency Meeting (optional)</label>
            <input
              placeholder="Meeting title (e.g. P0 Incident War Room)"
              value={emergency.meeting_title}
              onChange={(e) => setEmergency((prev) => ({ ...prev, meeting_title: e.target.value }))}
            />
            <div className="row" style={{ gap: 8, marginTop: 6 }}>
              <input
                type="date"
                value={emergency.meeting_date}
                onChange={(e) => setEmergency((prev) => ({ ...prev, meeting_date: e.target.value }))}
                style={{ flex: 1 }}
              />
              <input
                type="number"
                min="0"
                max="23"
                placeholder="Hour (e.g. 12)"
                value={emergency.meeting_start_hour}
                onChange={(e) => setEmergency((prev) => ({ ...prev, meeting_start_hour: e.target.value }))}
                style={{ width: 100 }}
              />
              <input
                type="number"
                min="15"
                max="240"
                placeholder="Min"
                value={emergency.meeting_duration}
                onChange={(e) => setEmergency((prev) => ({ ...prev, meeting_duration: Number(e.target.value) }))}
                style={{ width: 70 }}
              />
            </div>
            <input
              placeholder="Attendee emails, comma separated (optional)"
              value={emergency.meeting_attendees}
              onChange={(e) => setEmergency((prev) => ({ ...prev, meeting_attendees: e.target.value }))}
              style={{ marginTop: 6 }}
            />
          </div>
          <div className="row" style={{ gap: 8 }}>
            <label style={{ fontSize: 13, opacity: 0.7 }}>Calendar:</label>
            {["google", "teams"].map((p) => (
              <button
                key={p}
                className={emergency.calendar_provider === p ? "solid-btn" : "outline-btn"}
                style={{ padding: "4px 12px", fontSize: 12 }}
                onClick={() => setEmergency((prev) => ({ ...prev, calendar_provider: p }))}
              >
                {p === "google" ? "Google" : "Teams"}
              </button>
            ))}
          </div>
          <button
            className="solid-btn"
            onClick={() =>
              run(() =>
                api.post("/scheduler/emergency-override", {
                  reason: emergency.reason,
                  affected_task_ids: emergency.affected_task_ids.trim()
                    ? emergency.affected_task_ids
                        .split("\n")
                        .map((v) => v.trim())
                        .filter(Boolean)
                    : null,
                  user: emergency.user.trim() || null,
                  calendar_provider: emergency.calendar_provider || null,
                  meeting_title: emergency.meeting_title.trim() || null,
                  meeting_date: emergency.meeting_date || null,
                  meeting_start_hour: emergency.meeting_start_hour ? Number(emergency.meeting_start_hour) : null,
                  meeting_duration: emergency.meeting_duration || 60,
                  meeting_attendees: emergency.meeting_attendees.trim()
                    ? emergency.meeting_attendees.split(",").map((v) => v.trim()).filter(Boolean)
                    : null,
                }),
              )
            }
          >
            Trigger emergency
          </button>
        </article>
      )}

      {tab === "recovery" && (
        <article className="panel stack">
          <h3>Post emergency recovery</h3>
          <textarea
            placeholder="Resolved task ids, one per line"
            value={recovery.resolved_task_ids}
            onChange={(e) =>
              setRecovery((prev) => ({
                ...prev,
                resolved_task_ids: e.target.value,
              }))
            }
          />
          <input
            type="number"
            min="1"
            max="20"
            value={recovery.top_n}
            onChange={(e) =>
              setRecovery((prev) => ({
                ...prev,
                top_n: Number(e.target.value),
              }))
            }
          />
          <button
            className="solid-btn"
            onClick={() =>
              run(() =>
                api.post("/scheduler/post-emergency-recovery", {
                  resolved_task_ids: recovery.resolved_task_ids
                    .split("\n")
                    .map((v) => v.trim())
                    .filter(Boolean),
                  top_n: recovery.top_n,
                }),
              )
            }
          >
            Run recovery
          </button>
        </article>
      )}

      {tab === "risks" && (
        <article className="panel stack">
          <h3>Deadline risk and escalations</h3>
          <div className="row">
            <button
              className="outline-btn"
              onClick={() => run(() => api.get("/scheduler/deadline-risks"))}
            >
              Scan risks
            </button>
            <button
              className="outline-btn"
              onClick={() => run(() => api.get("/scheduler/escalations"))}
            >
              Check escalations
            </button>
          </div>
        </article>
      )}

      {tab === "schedule" && (
        <article className="panel stack">
          <h3>Schedule suggestions</h3>
          <input
            type="number"
            min="1"
            max="20"
            value={topN}
            onChange={(e) => setTopN(Number(e.target.value))}
          />
          <button
            className="solid-btn"
            onClick={() =>
              run(() =>
                api.get("/scheduler/suggest-schedule", {
                  params: { top_n: topN },
                }),
              )
            }
          >
            Generate schedule
          </button>
        </article>
      )}

      {output && (
        <article className="panel stack">
          <h3>Result</h3>
          {Array.isArray(output.schedule_suggestions) &&
            output.schedule_suggestions.length > 0 && (
              <table className="table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Priority</th>
                    <th>Score</th>
                    <th>Start</th>
                    <th>End</th>
                  </tr>
                </thead>
                <tbody>
                  {output.schedule_suggestions.map((item) => (
                    <tr key={item.id || item.title}>
                      <td>{item.title}</td>
                      <td>{item.priority}</td>
                      <td>{item.priority_score}</td>
                      <td>{formatDate(item.suggested_start)}</td>
                      <td>{formatDate(item.suggested_end)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          <pre style={{ margin: 0, whiteSpace: "pre-wrap", color: "#9bb2a7" }}>
            {JSON.stringify(output, null, 2)}
          </pre>
        </article>
      )}
    </section>
  );
}

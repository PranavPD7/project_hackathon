import { useEffect, useState } from "react";
import { api, formatDate, safeError } from "../lib/api";

export default function BlockersPage() {
  const [showResolved, setShowResolved] = useState(false);
  const [blockers, setBlockers] = useState([]);
  const [message, setMessage] = useState(null);
  const [draft, setDraft] = useState({ description: "", severity: "High" });

  const loadBlockers = async () => {
    try {
      const response = await api.get("/blockers/", {
        params: { unresolved_only: !showResolved },
      });
      setBlockers(response.data || []);
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Failed to load blockers"),
      });
    }
  };

  useEffect(() => {
    loadBlockers();
  }, [showResolved]);

  const resolveBlocker = async (id) => {
    try {
      await api.patch(`/blockers/${id}/resolve`);
      setMessage({ type: "ok", text: "Blocker resolved." });
      loadBlockers();
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Could not resolve blocker"),
      });
    }
  };

  const addBlocker = async () => {
    if (!draft.description.trim()) {
      setMessage({ type: "error", text: "Description is required." });
      return;
    }
    try {
      const response = await api.post("/blockers/", draft);
      const recurrence = response.data?.recurrence_count || 1;
      setMessage({
        type: recurrence > 1 ? "error" : "ok",
        text:
          recurrence > 1
            ? `Recurring blocker detected (${recurrence}x).`
            : "Blocker added.",
      });
      setDraft({ description: "", severity: "High" });
      loadBlockers();
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Could not add blocker"),
      });
    }
  };

  return (
    <section className="stack">
      <article className="panel stack">
        <div className="row">
          <label>
            <input
              type="checkbox"
              checked={showResolved}
              onChange={(e) => setShowResolved(e.target.checked)}
            />{" "}
            Show resolved blockers
          </label>
        </div>
      </article>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      <article className="panel">
        <h3>{blockers.length} blockers</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Description</th>
              <th>Severity</th>
              <th>Recurrence</th>
              <th>Created</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {blockers.map((blocker) => (
              <tr key={blocker.id}>
                <td>{blocker.description}</td>
                <td>{blocker.severity}</td>
                <td>{blocker.recurrence_count || 1}</td>
                <td>{formatDate(blocker.created_at)}</td>
                <td>
                  {blocker.is_resolved ? (
                    "Resolved"
                  ) : (
                    <button
                      className="outline-btn"
                      onClick={() => resolveBlocker(blocker.id)}
                    >
                      Resolve
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>

      <article className="panel stack">
        <h3>Add blocker</h3>
        <textarea
          placeholder="Blocker description"
          value={draft.description}
          onChange={(e) =>
            setDraft((prev) => ({ ...prev, description: e.target.value }))
          }
        />
        <div className="row">
          <select
            value={draft.severity}
            onChange={(e) =>
              setDraft((prev) => ({ ...prev, severity: e.target.value }))
            }
          >
            {["Low", "Medium", "High", "Critical"].map((severity) => (
              <option key={severity}>{severity}</option>
            ))}
          </select>
          <button className="solid-btn" onClick={addBlocker}>
            Add blocker
          </button>
        </div>
      </article>
    </section>
  );
}

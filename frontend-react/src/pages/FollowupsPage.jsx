import { useEffect, useMemo, useState } from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { api, formatDate, safeError } from "../lib/api";

const COLORS = ["#ddb53c", "#47cf8f", "#f39d4e", "#ff6b70", "#5dc0ff"];

export default function FollowupsPage() {
  const [filters, setFilters] = useState({
    unsent_only: true,
    follow_up_type: "All",
  });
  const [followups, setFollowups] = useState([]);
  const [allFollowups, setAllFollowups] = useState([]);
  const [message, setMessage] = useState(null);

  const load = async () => {
    try {
      const params = { unsent_only: filters.unsent_only };
      if (filters.follow_up_type !== "All") {
        params.follow_up_type = filters.follow_up_type;
      }
      const [list, all] = await Promise.all([
        api.get("/followups/", { params }),
        api.get("/followups/"),
      ]);
      setFollowups(list.data || []);
      setAllFollowups(all.data || []);
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Could not load followups"),
      });
    }
  };

  useEffect(() => {
    load();
  }, [filters.unsent_only, filters.follow_up_type]);

  const markSent = async (id) => {
    try {
      await api.patch(`/followups/${id}/mark-sent`);
      setMessage({ type: "ok", text: "Follow up marked as sent." });
      load();
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Could not mark follow up"),
      });
    }
  };

  const chartData = useMemo(() => {
    const counts = {};
    for (const item of allFollowups) {
      const type = item.follow_up_type || "unknown";
      counts[type] = (counts[type] || 0) + 1;
    }
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [allFollowups]);

  return (
    <section className="stack">
      <article className="panel">
        <div className="row">
          <label>
            <input
              type="checkbox"
              checked={filters.unsent_only}
              onChange={(e) =>
                setFilters((prev) => ({
                  ...prev,
                  unsent_only: e.target.checked,
                }))
              }
            />{" "}
            Show unsent only
          </label>
          <select
            value={filters.follow_up_type}
            onChange={(e) =>
              setFilters((prev) => ({
                ...prev,
                follow_up_type: e.target.value,
              }))
            }
          >
            {[
              "All",
              "sync",
              "escalation",
              "reminder",
              "email",
              "notification",
            ].map((type) => (
              <option key={type}>{type}</option>
            ))}
          </select>
        </div>
      </article>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      <article className="panel">
        <h3>{followups.length} follow ups</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Description</th>
              <th>Type</th>
              <th>Assignee</th>
              <th>Due</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {followups.map((item) => (
              <tr key={item.id}>
                <td>{item.description}</td>
                <td>{item.follow_up_type}</td>
                <td>{item.assignee || "-"}</td>
                <td>{formatDate(item.due_date)}</td>
                <td>
                  {item.is_sent ? (
                    "Sent"
                  ) : (
                    <button
                      className="outline-btn"
                      onClick={() => markSent(item.id)}
                    >
                      Mark sent
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>

      <article className="panel">
        <h3>Follow up distribution</h3>
        <div style={{ height: 250 }}>
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={chartData}
                dataKey="value"
                nameKey="name"
                outerRadius={90}
              >
                {chartData.map((entry, index) => (
                  <Cell key={entry.name} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </article>
    </section>
  );
}

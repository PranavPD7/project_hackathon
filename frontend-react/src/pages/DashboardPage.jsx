import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  PieChart, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Legend,
} from "recharts";
import { ArrowUpRight, Clock3, Sparkles, TriangleAlert, Lock, Upload, ClipboardList } from "lucide-react";
import { api, formatDate, safeError } from "../lib/api";
import StatCard from "../components/StatCard";

const COLORS = {
  Critical: "#ff6b70", High: "#f39d4e", Medium: "#ddb53c", Low: "#47cf8f",
};
const STATUS_COLORS = {
  Pending: "#ff6b70", "In Progress": "#5dc0ff", Done: "#47cf8f", Blocked: "#f39d4e", Escalated: "#c084fc",
};

export default function DashboardPage({ context }) {
  const user = context.user;
  const [data, setData] = useState({ meetings: [], tasks: [], blockers: [], followups: [], risks: [] });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError("");
      try {
        if (user.mode === "Manager") {
          const [meetings, tasks, blockers, followups, riskResp] = await Promise.all([
            api.get("/meetings/"),
            api.get("/tasks/"),
            api.get("/blockers/"),
            api.get("/followups/", { params: { unsent_only: true } }),
            api.get("/scheduler/deadline-risks"),
          ]);
          setData({
            meetings: meetings.data || [],
            tasks: tasks.data || [],
            blockers: blockers.data || [],
            followups: followups.data || [],
            risks: riskResp.data?.at_risk_tasks || [],
          });
        } else {
          const [tasks, blockers] = await Promise.all([
            api.get("/tasks/", { params: { owner: user.username } }),
            api.get("/blockers/", { params: { unresolved_only: true } }),
          ]);
          setData({
            meetings: [],
            tasks: tasks.data || [],
            blockers: blockers.data || [],
            followups: [],
            risks: [],
          });
        }
      } catch (err) {
        setError(safeError(err, "Failed to load dashboard"));
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [user.mode, user.username]);

  // Derived data
  const pending = useMemo(() => data.tasks.filter(t => t.status !== "Done"), [data.tasks]);
  const doneTasks = useMemo(() => data.tasks.filter(t => t.status === "Done"), [data.tasks]);
  const openTasks = pending;

  // Urgent + blocked tasks
  const { urgentTasks, blockedTasks } = useMemo(() => {
    const blockerDescs = (data.blockers || []).map(b => (b.description || "").toLowerCase());
    const now = Date.now();
    const urgent = [];
    const blocked = [];
    for (const t of pending) {
      const titleLower = (t.title || "").toLowerCase();
      const isBlocked = blockerDescs.some(d => d && (titleLower.includes(d) || d.includes(titleLower))) || t.dependency;
      if (isBlocked) {
        blocked.push(t);
        continue;
      }
      if (t.deadline) {
        try {
          const dl = new Date(t.deadline).getTime();
          const hoursLeft = (dl - now) / 3600000;
          if (hoursLeft > 0 && hoursLeft <= 24) {
            urgent.push({ ...t, hoursLeft });
          }
        } catch {}
      }
    }
    return { urgentTasks: urgent.sort((a, b) => a.hoursLeft - b.hoursLeft), blockedTasks: blocked };
  }, [pending, data.blockers]);

  // Charts
  const priorityBreakdown = useMemo(() => {
    const counts = {};
    for (const t of data.tasks) { const k = t.priority || "Medium"; counts[k] = (counts[k] || 0) + 1; }
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [data.tasks]);

  const statusBreakdown = useMemo(() => {
    const counts = {};
    for (const t of data.tasks) { const k = t.status || "Pending"; counts[k] = (counts[k] || 0) + 1; }
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [data.tasks]);

  const riskBreakdown = useMemo(() => {
    const counts = {};
    for (const m of data.meetings) { const k = m.risk_level || "Low"; counts[k] = (counts[k] || 0) + 1; }
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [data.meetings]);

  const topOpenTasks = useMemo(
    () => [...openTasks].sort((a, b) => (b.priority_score || 0) - (a.priority_score || 0)).slice(0, 8),
    [openTasks]
  );

  if (loading) return <div className="panel" style={{ padding: 24 }}>Loading dashboard...</div>;
  if (error) return <div className="msg-error">{error}</div>;

  // ═══════════ MANAGER MODE ═══════════
  if (user.mode === "Manager") {
    return (
      <section className="stack">
        <div style={{ display: "flex", justifyContent: "flex-end" }}>
          <Link to="/ingest" className="solid-btn ingest-btn"><Upload size={16} /> Ingest Meeting</Link>
        </div>
        <section className="hero-panel">
          <div>
            <h3 className="hero-title">Your AI co-pilot has already triaged the workday.</h3>
            <p className="hero-copy">Focus on the meetings that matter, clear blockers quickly, and let the scheduler absorb the routine prioritization work.</p>
          </div>
          <div className="hero-mini-grid">
            <div className="hero-mini-card"><Sparkles size={16} /><strong>{data.followups.length}</strong><span>follow-ups queued</span></div>
            <div className="hero-mini-card"><TriangleAlert size={16} /><strong>{data.blockers.length}</strong><span>active blockers</span></div>
            <div className="hero-mini-card"><Clock3 size={16} /><strong>{openTasks.length}</strong><span>open actions</span></div>
          </div>
        </section>

        {/* KPI Cards — non-redundant with hero mini-grid */}
        <div className="grid-cards">
          <StatCard label="Meetings" value={data.meetings.length} caption="on calendar" />
          <StatCard label="Total Tasks" value={data.tasks.length} caption="across team" />
          <StatCard label="Open Tasks" value={openTasks.length} caption="need attention" tone="gold" />
          <StatCard label="Due in 24h" value={urgentTasks.length} caption="urgent deadline" tone="danger" />
        </div>

        {/* Charts */}
        <div className="row">
          <article className="panel">
            <h3>Risk Distribution</h3>
            <div style={{ height: 280 }}>
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={riskBreakdown} dataKey="value" nameKey="name" outerRadius={90} innerRadius={46} paddingAngle={2}>
                    {riskBreakdown.map(e => <Cell key={e.name} fill={COLORS[e.name] || "#47cf8f"} />)}
                  </Pie>
                  <Tooltip contentStyle={{ background: "#0b2a22", border: "1px solid #194238", borderRadius: 10, color: "#edf4ef" }} />
                  <Legend wrapperStyle={{ fontSize: 12, color: "#90a99e" }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </article>
          <article className="panel">
            <h3>Task Priority Breakdown</h3>
            <div style={{ height: 280 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={priorityBreakdown}>
                  <XAxis dataKey="name" stroke="#89a398" fontSize={12} />
                  <YAxis stroke="#89a398" fontSize={12} />
                  <Tooltip contentStyle={{ background: "#0b2a22", border: "1px solid #194238", borderRadius: 10, color: "#edf4ef" }} />
                  <Bar dataKey="value" radius={[8, 8, 0, 0]} fill="#ddb53c" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </article>
        </div>

        {/* Deadline Risk Alerts */}
        {data.risks.length > 0 && (
          <article className="panel stack">
            <h3 style={{ color: "#ff9ca5" }}>⚠ Deadline Risk Alerts ({data.risks.length})</h3>
            <div className="scrollable-list">
              {data.risks.slice(0, 8).map((t, i) => (
                <div key={i} className="msg-error" style={{ padding: "10px 14px", marginBottom: 4 }}>
                  <strong>{t.title}</strong> — Owner: {t.owner || "—"} | Deadline: {formatDate(t.deadline)} | Risk: {((t.deadline_proximity || 0) * 100).toFixed(0)}%
                </div>
              ))}
            </div>
          </article>
        )}

        {/* Meetings + Priority Focus */}
        <div className="dashboard-columns">
          <article className="panel invite-panel">
            <div className="section-head">
              <div><h3>Recent Meetings</h3><p>Latest ingested meetings with risk signals.</p></div>
              <span className="panel-link">View all <ArrowUpRight size={15} /></span>
            </div>
            <div className="invite-list scrollable-list">
              {data.meetings.slice(0, 6).map(item => (
                <article key={item.id} className="invite-item">
                  <div className="invite-score">{Math.round((item.risk_score || 0.5) * 100)}</div>
                  <div className="invite-copy">
                    <div className="invite-tags">
                      <span className="invite-tag invite-tag-gold">{item.risk_level || "Medium"}</span>
                      <span className="invite-tag">Meeting</span>
                      {(item.blocker_count || 0) > 0 && <span className="invite-tag invite-tag-danger">Blockers</span>}
                    </div>
                    <h4>{item.title}</h4>
                    <p>{formatDate(item.meeting_date)}</p>
                  </div>
                  <div className="invite-meta">
                    <span>{item.task_count || 0} tasks</span>
                    <span>{item.blocker_count || 0} blockers</span>
                  </div>
                </article>
              ))}
            </div>
          </article>

          <article className="panel task-focus-panel">
            <div className="section-head">
              <div><h3>Priority Focus</h3><p>Highest scoring open tasks.</p></div>
            </div>
            <div className="focus-list scrollable-list">
              {topOpenTasks.map(task => (
                <div key={task.id} className="focus-item">
                  <div>
                    <strong>{task.title}</strong>
                    <p>{task.owner || "Unassigned"} · {task.priority}</p>
                  </div>
                  <span>{(task.priority_score || 0).toFixed(2)}</span>
                </div>
              ))}
            </div>
          </article>
        </div>
      </section>
    );
  }

  // ═══════════ USER MODE — Personal Dashboard ═══════════
  const inProgress = pending.filter(t => t.status === "In Progress").length;
  const pendingCount = pending.filter(t => t.status === "Pending").length;
  const completion = data.tasks.length ? `${Math.round(doneTasks.length * 100 / data.tasks.length)}%` : "N/A";

  return (
    <section className="stack">
      <div style={{ display: "flex", justifyContent: "flex-end" }}>
        <Link to="/ingest" className="solid-btn ingest-btn"><Upload size={16} /> Ingest Meeting</Link>
      </div>
      {/* Hero panel — charts left, cards right */}
      <section className="hero-panel">
        <div>
          <h3 className="hero-title">Hey {user.username}!</h3>
          <p className="hero-copy">Your day is already sorted into what needs action first. Review your workload below, or use the AI assistant to plan or rebalance.</p>

          <div className="row" style={{ marginTop: 28, gridTemplateColumns: "1fr 1fr" }}>
            <div className="hero-mini-card" style={{ borderColor: "rgba(255,91,102,0.3)", background: "rgba(255,91,102,0.08)", padding: "20px 18px" }}>
              <TriangleAlert size={20} style={{ color: "#ff6b70" }} />
              <strong style={{ color: "#ff6b70", fontSize: 32 }}>{urgentTasks.length}</strong>
              <span>due in 24h tasks</span>
            </div>
            <div className="hero-mini-card" style={{ borderColor: "rgba(221,181,60,0.3)", padding: "20px 18px" }}>
              <Clock3 size={20} />
              <strong style={{ color: "var(--gold-strong)", fontSize: 32 }}>{pendingCount}</strong>
              <span>pending tasks</span>
            </div>
          </div>

          <div className="row" style={{ marginTop: 20 }}>
            <article className="panel" style={{ padding: 14 }}>
              <h3 style={{ fontSize: 14, margin: "0 0 8px" }}>Priority Breakdown</h3>
              <div style={{ height: 200 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={priorityBreakdown} dataKey="value" nameKey="name" outerRadius={70} innerRadius={36} paddingAngle={2}>
                      {priorityBreakdown.map(e => <Cell key={e.name} fill={COLORS[e.name] || "#47cf8f"} />)}
                    </Pie>
                    <Tooltip contentStyle={{ background: "#0b2a22", border: "1px solid #194238", borderRadius: 10, color: "#edf4ef" }} />
                    <Legend wrapperStyle={{ fontSize: 11, color: "#90a99e" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </article>
            <article className="panel" style={{ padding: 14 }}>
              <h3 style={{ fontSize: 14, margin: "0 0 8px" }}>Status Overview</h3>
              <div style={{ height: 200 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={statusBreakdown} dataKey="value" nameKey="name" outerRadius={70} innerRadius={36} paddingAngle={2}>
                      {statusBreakdown.map(e => <Cell key={e.name} fill={STATUS_COLORS[e.name] || "#5dc0ff"} />)}
                    </Pie>
                    <Tooltip contentStyle={{ background: "#0b2a22", border: "1px solid #194238", borderRadius: 10, color: "#edf4ef" }} />
                    <Legend wrapperStyle={{ fontSize: 11, color: "#90a99e" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </article>
          </div>
        </div>
        <div className="hero-mini-grid">
          <div className="hero-mini-card"><ClipboardList size={16} /><strong>{data.tasks.length}</strong><span>total tasks</span></div>
          <div className="hero-mini-card" style={{ borderColor: "rgba(243,157,78,0.3)", background: "rgba(243,157,78,0.08)" }}><Lock size={16} style={{ color: "#f39d4e" }} /><strong style={{ color: "#f39d4e" }}>{blockedTasks.length}</strong><span>blocked tasks</span></div>
          <div className="hero-mini-card" style={{ borderColor: "rgba(71,207,143,0.3)" }}><ArrowUpRight size={16} /><strong style={{ color: "var(--mint)" }}>{inProgress}</strong><span>in progress tasks</span></div>
          <div className="hero-mini-card" style={{ borderColor: "rgba(71,207,143,0.3)" }}><Sparkles size={16} /><strong style={{ color: "var(--mint)" }}>{doneTasks.length}</strong><span>done tasks</span></div>
          <div className="hero-mini-card"><Sparkles size={16} /><strong>{completion}</strong><span>completion rate</span></div>
        </div>
      </section>

      {/* Urgent + Blocked alerts — stacked with scroll */}
      {urgentTasks.length > 0 && (
        <article className="panel" style={{ borderColor: "rgba(255,91,102,0.3)", padding: 16 }}>
          <h3 style={{ color: "#ff9ca5", margin: "0 0 10px", fontSize: 15 }}>⏰ {urgentTasks.length} due within 24h</h3>
          <div className="scrollable-list">
            {urgentTasks.map((t, i) => (
              <div key={i} className="msg-error" style={{ marginBottom: 4, padding: "6px 10px", fontSize: 13 }}>
                <strong>{Math.round(t.hoursLeft)}h</strong> — {t.title}
              </div>
            ))}
          </div>
        </article>
      )}
      {blockedTasks.length > 0 && (
        <article className="panel" style={{ borderColor: "rgba(243,157,78,0.3)", padding: 16 }}>
          <h3 style={{ color: "#ffc176", margin: "0 0 10px", fontSize: 15 }}>🚧 {blockedTasks.length} blocked</h3>
          <div className="scrollable-list">
            {blockedTasks.map((t, i) => (
              <div key={i} className="msg-info" style={{ marginBottom: 4, padding: "6px 10px", fontSize: 13 }}>
                {t.title} ({t.priority})
              </div>
            ))}
          </div>
        </article>
      )}

    </section>
  );
}

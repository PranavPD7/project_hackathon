import { useEffect, useState } from "react";
import { api, formatDate, safeError } from "../lib/api";

const STATUS = [
  "All",
  "Pending",
  "In Progress",
  "Blocked",
  "Escalated",
  "Done",
];

const PRIORITY = ["All", "Critical", "High", "Medium", "Low"];

export default function TasksPage({ context }) {
  const user = context.user;
  const [filters, setFilters] = useState({
    status_filter: "All",
    priority: "All",
    owner: user.mode === "Manager" ? "" : user.username,
  });
  const [tasks, setTasks] = useState([]);
  const [message, setMessage] = useState(null);
  const [newTask, setNewTask] = useState({
    title: "",
    owner: "",
    deadline_raw: "",
    priority: "Medium",
    dependency: "",
  });

  const loadTasks = async () => {
    setMessage(null);
    try {
      const params = {};
      if (filters.status_filter !== "All") {
        params.status_filter = filters.status_filter;
      }
      if (filters.priority !== "All") {
        params.priority = filters.priority;
      }
      if (filters.owner) {
        params.owner = filters.owner;
      }

      const response = await api.get("/tasks/", { params });
      const nextTasks = response.data || [];
      setTasks(nextTasks);
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Could not load tasks"),
      });
    }
  };

  useEffect(() => {
    loadTasks();
  }, []);

  const openCount = tasks.filter((task) => task.status !== "Done").length;
  const criticalCount = tasks.filter(
    (task) => task.priority === "Critical",
  ).length;
  const doneCount = tasks.filter((task) => task.status === "Done").length;

  const addTask = async () => {
    if (!newTask.title.trim()) {
      setMessage({ type: "error", text: "Task title is required." });
      return;
    }

    try {
      await api.post("/tasks/", {
        title: newTask.title,
        owner: newTask.owner || null,
        deadline_raw: newTask.deadline_raw || null,
        priority: newTask.priority,
        dependency: newTask.dependency || null,
      });
      setMessage({ type: "ok", text: "Task created." });
      setNewTask({
        title: "",
        owner: "",
        deadline_raw: "",
        priority: "Medium",
        dependency: "",
      });
      loadTasks();
    } catch (error) {
      setMessage({
        type: "error",
        text: safeError(error, "Task creation failed"),
      });
    }
  };

  return (
    <section className="stack">
      <section className="hero-panel hero-panel-compact">
        <div style={{ flex: 1 }}>
          <h3 className="hero-title">Keep priorities clear and edits fast.</h3>
          <p className="hero-copy">
            Filter the live task list, update ownership and status inline, and
            add new work without leaving the workspace.
          </p>
        </div>
        <div className="hero-metric-strip">
          <div className="metric-pill">
            <strong>{tasks.length}</strong>
            <span>Total tasks</span>
          </div>
          <div className="metric-pill">
            <strong>{openCount}</strong>
            <span>Open items</span>
          </div>
          <div className="metric-pill metric-pill-danger">
            <strong>{criticalCount}</strong>
            <span>Critical</span>
          </div>
          <div className="metric-pill metric-pill-success">
            <strong>{doneCount}</strong>
            <span>Done</span>
          </div>
        </div>
      </section>

      <article className="panel stack">
        <h3>Task filters</h3>
        <div className="row">
          <select
            value={filters.status_filter}
            onChange={(event) =>
              setFilters((prev) => ({
                ...prev,
                status_filter: event.target.value,
              }))
            }
          >
            {STATUS.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
          <select
            value={filters.priority}
            onChange={(event) =>
              setFilters((prev) => ({ ...prev, priority: event.target.value }))
            }
          >
            {PRIORITY.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
          <input
            value={filters.owner}
            disabled={user.mode !== "Manager"}
            onChange={(event) =>
              setFilters((prev) => ({ ...prev, owner: event.target.value }))
            }
            placeholder="Owner"
          />
        </div>
        <button className="outline-btn" onClick={loadTasks}>
          Apply filters
        </button>
      </article>

      {message && (
        <div className={`msg-${message.type === "ok" ? "ok" : "error"}`}>
          {message.text}
        </div>
      )}

      <article className="panel">
        <h3>{tasks.length} tasks</h3>
        <div className="scrollable-list" style={{ maxHeight: 460 }}>
          <table className="table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Owner</th>
                <th>Priority</th>
                <th>Status</th>
                <th>Deadline</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.id}>
                  <td>
                    <div className="task-title-cell">
                      <strong>{task.title}</strong>
                      <span>{(task.priority_score || 0).toFixed(2)} score</span>
                    </div>
                  </td>
                  <td>{task.owner || "-"}</td>
                  <td>
                    <select
                      className="inline-select"
                      value={task.priority || "Medium"}
                      onChange={async (e) => {
                        const newPriority = e.target.value;
                        setTasks(items => items.map(item => item.id === task.id ? { ...item, priority: newPriority } : item));
                        try {
                          await api.patch(`/tasks/${task.id}`, { priority: newPriority });
                          setMessage({ type: "ok", text: "Priority updated." });
                        } catch (err) { setMessage({ type: "error", text: safeError(err) }); }
                      }}
                    >
                      {["Low", "Medium", "High", "Critical"].map(p => <option key={p}>{p}</option>)}
                    </select>
                  </td>
                  <td>
                    <select
                      className="inline-select"
                      value={task.status || "Pending"}
                      onChange={async (e) => {
                        const newStatus = e.target.value;
                        setTasks(items => items.map(item => item.id === task.id ? { ...item, status: newStatus } : item));
                        try {
                          await api.patch(`/tasks/${task.id}`, { status: newStatus });
                          setMessage({ type: "ok", text: "Status updated." });
                        } catch (err) { setMessage({ type: "error", text: safeError(err) }); }
                      }}
                    >
                      {["Pending", "In Progress", "Done", "Blocked", "Escalated"].map(s => <option key={s}>{s}</option>)}
                    </select>
                  </td>
                  <td>{formatDate(task.deadline)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </article>

      <article className="panel stack">
        <h3>Add Manual Task</h3>
          <div className="row">
            <input
              placeholder="Task title"
              value={newTask.title}
              onChange={(event) =>
                setNewTask((prev) => ({ ...prev, title: event.target.value }))
              }
            />
            <input
              placeholder="Owner"
              value={newTask.owner}
              onChange={(event) =>
                setNewTask((prev) => ({ ...prev, owner: event.target.value }))
              }
            />
            <input
              placeholder="Deadline (text)"
              value={newTask.deadline_raw}
              onChange={(event) =>
                setNewTask((prev) => ({
                  ...prev,
                  deadline_raw: event.target.value,
                }))
              }
            />
          </div>
          <div className="row">
            <select
              value={newTask.priority}
              onChange={(event) =>
                setNewTask((prev) => ({ ...prev, priority: event.target.value }))
              }
            >
              {["Low", "Medium", "High", "Critical"].map((priority) => (
                <option key={priority}>{priority}</option>
              ))}
            </select>
            <input
              placeholder="Dependency"
              value={newTask.dependency}
              onChange={(event) =>
                setNewTask((prev) => ({
                  ...prev,
                  dependency: event.target.value,
                }))
              }
            />
            <button className="solid-btn" onClick={addTask}>
              Create task
            </button>
          </div>
        </article>
    </section>
  );
}

import { Navigate, Route, Routes } from "react-router-dom";
import { useMemo, useState } from "react";
import Layout from "./components/Layout";
import DashboardPage from "./pages/DashboardPage";
import CalendarPage from "./pages/CalendarPage";
import TeamsCalendarPage from "./pages/TeamsCalendarPage";
import IngestPage from "./pages/IngestPage";
import TasksPage from "./pages/TasksPage";
import BlockersPage from "./pages/BlockersPage";
import SchedulerPage from "./pages/SchedulerPage";
import FollowupsPage from "./pages/FollowupsPage";
import MemoryPage from "./pages/MemoryPage";
import AssistantPage from "./pages/AssistantPage";

const SESSION_KEY = "meetingiq_session";

function LoginScreen({ onLogin }) {
  const [mode, setMode] = useState("User");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");

  const handleLogin = () => {
    const cleaned = mode === "Manager" ? "Manager" : username.trim();
    if (!cleaned) return;
    const emailVal = mode === "Manager" ? "" : email.trim();
    if (mode === "User" && !emailVal) return;
    onLogin({ username: cleaned, email: emailVal, mode });
  };

  return (
    <div className="login-shell">
      <div className="login-grid">
        <div className="login-card login-card-main">
          <p className="chip">MeetingIQ</p>
          <h1>AI Workflow Orchestration Assistant</h1>
          <p className="login-copy">
            Transform meetings into clear priorities, risks, and next actions
            with a calmer, more executive workspace.
          </p>

          <div className="mode-switch">
            <button
              className={mode === "User" ? "active" : ""}
              onClick={() => setMode("User")}
            >
              User
            </button>
            <button
              className={mode === "Manager" ? "active" : ""}
              onClick={() => setMode("Manager")}
            >
              Manager
            </button>
          </div>

          {mode === "User" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <input
                className="field"
                placeholder="Your name"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
              <input
                className="field"
                type="email"
                placeholder="Email (for reminders & invites)"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleLogin();
                }}
              />
            </div>
          ) : (
            <div className="hint-box">Signed in as Manager (team admin).</div>
          )}

          <button
            className="solid-btn wide"
            onClick={handleLogin}
          >
            Sign In
          </button>
        </div>

        <div className="login-card login-card-preview">
          <div className="preview-badge">Today</div>
          <h2>See what matters before your first meeting starts.</h2>
          <div className="preview-stack">
            <div className="preview-metric">
              <span>3</span>
              <p>priority meetings</p>
            </div>
            <div className="preview-metric">
              <span>63</span>
              <p>avg. relevance score</p>
            </div>
            <div className="preview-metric preview-metric-accent">
              <span>2.3h</span>
              <p>time reclaimable</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Protected({ user, managerOnly = false, children }) {
  if (!user) return <Navigate to="/" replace />;
  if (managerOnly && user.mode !== "Manager") return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    try { return JSON.parse(raw); } catch { return null; }
  });

  const context = useMemo(() => ({ user }), [user]);

  if (!user) {
    return (
      <LoginScreen
        onLogin={(session) => {
          localStorage.setItem(SESSION_KEY, JSON.stringify(session));
          setUser(session);
        }}
      />
    );
  }

  return (
    <Layout
      user={user}
      onLogout={() => {
        localStorage.removeItem(SESSION_KEY);
        setUser(null);
      }}
    >
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Protected user={user}><DashboardPage context={context} /></Protected>} />
        <Route path="/calendar" element={<Protected user={user}><CalendarPage context={context} /></Protected>} />
        <Route path="/teams-calendar" element={<Protected user={user}><TeamsCalendarPage context={context} /></Protected>} />
        <Route path="/tasks" element={<Protected user={user}><TasksPage context={context} /></Protected>} />
        <Route path="/memory" element={<Protected user={user}><MemoryPage /></Protected>} />
        <Route path="/assistant" element={<Protected user={user}><AssistantPage context={context} /></Protected>} />
        <Route path="/ingest" element={<Protected user={user}><IngestPage context={context} /></Protected>} />
        <Route path="/blockers" element={<Protected user={user} managerOnly><BlockersPage /></Protected>} />
        <Route path="/scheduler" element={<Protected user={user} managerOnly><SchedulerPage /></Protected>} />
        <Route path="/followups" element={<Protected user={user} managerOnly><FollowupsPage /></Protected>} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Layout>
  );
}

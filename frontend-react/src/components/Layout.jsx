import { useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  CalendarDays,
  ClipboardList,
  AlertTriangle,
  Flag,
  Upload,
  Kanban,
  Calendar,
  LogOut,
  User,
} from "lucide-react";
import FloatingChat from "./FloatingChat";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: Kanban, managerOnly: false },
  { to: "/calendar", label: "Google Calendar", icon: CalendarDays, managerOnly: false },
  { to: "/teams-calendar", label: "Microsoft Teams", icon: Calendar, managerOnly: false },
  { to: "/ingest", label: "Ingest Meeting", icon: Upload, managerOnly: false },
  { to: "/tasks", label: "Tasks", icon: ClipboardList, managerOnly: false },
  { to: "/blockers", label: "Blockers", icon: AlertTriangle, managerOnly: true },
  { to: "/scheduler", label: "Scheduler", icon: CalendarDays, managerOnly: true },
  { to: "/followups", label: "Follow Ups", icon: Flag, managerOnly: true },
];

export default function Layout({ user, onLogout, children }) {
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const subtitle = user.mode === "Manager" ? "Manager Console" : "Personal Workspace";
  const currentSection = navItems.find((item) => item.to === location.pathname);

  return (
    <div className={`app-frame ${collapsed ? "sidebar-collapsed" : ""}`}>
      <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
        <div className="sidebar-glow" />

        {/* Profile + brand badge */}
        <div className="sidebar-profile-row">
          <div className="brand-badge" onClick={() => setCollapsed(c => !c)} title={collapsed ? "Expand sidebar" : "Collapse sidebar"} style={{ cursor: "pointer" }}>✦</div>
          {!collapsed && (
            <div className="sidebar-profile-info">
              <strong>{user.username}</strong>
              <span style={{ fontSize: 10, opacity: 0.6 }}>{user.email}</span>
              <span>{user.mode} · MeetingIQ</span>
            </div>
          )}
          {!collapsed && (
            <button className="sidebar-logout-btn-text" onClick={onLogout}>Sign out</button>
          )}
        </div>

        <nav className="sidebar-nav">
          {navItems
            .filter((item) => !item.managerOnly || user.mode === "Manager")
            .map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
                  title={collapsed ? item.label : undefined}
                >
                  <Icon size={17} />
                  {!collapsed && <span>{item.label}</span>}
                </NavLink>
              );
            })}
        </nav>

      </aside>

      <main className="main-panel">
        {children}
      </main>

      <FloatingChat user={user} />
    </div>
  );
}

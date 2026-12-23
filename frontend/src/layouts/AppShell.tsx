import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  GraphIcon,
  HomeIcon,
  LibraryIcon,
  MenuIcon,
  PlugIcon,
  PlusIcon,
  SettingsIcon,
  SparkIcon,
} from "../components/Icons";
import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: HomeIcon, end: true },
  { to: "/knowledge", label: "My Knowledge", icon: LibraryIcon },
  { to: "/add", label: "Add Knowledge", icon: PlusIcon },
  { to: "/assistant", label: "AI Assistant", icon: SparkIcon },
  { to: "/graph", label: "Knowledge Graph", icon: GraphIcon },
  { to: "/integrations", label: "Integrations", icon: PlugIcon },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="mv-shell">
      <header className="mv-mobile-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <img src="/assets/logo.png" alt="" className="mv-brand-logo" />
          <span className="mv-brand-name">MindVault</span>
        </div>
        <button
          type="button"
          className="mv-btn mv-btn-secondary mv-btn-sm"
          onClick={() => setDrawerOpen((prev) => !prev)}
          aria-label="Toggle navigation"
        >
          <MenuIcon />
          Menu
        </button>
      </header>

      <aside className={`mv-sidebar ${drawerOpen ? "open" : ""}`}>
        <div>
          <div className="mv-brand">
            <img src="/assets/logo.png" alt="" className="mv-brand-logo" />
            <span className="mv-brand-name">MindVault</span>
          </div>

          <nav className="mv-nav" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setDrawerOpen(false)}
                  className={({ isActive }) => `mv-nav-link ${isActive ? "active" : ""}`}
                >
                  <Icon />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="mv-sidebar-footer">
          {user && (
            <div className="mv-user-chip">
              <div className="mv-user-name">{user.name}</div>
              <div className="mv-user-email">{user.email}</div>
            </div>
          )}
          <button
            type="button"
            className="mv-btn mv-btn-secondary mv-btn-sm"
            onClick={() => void logout()}
            style={{ width: "100%" }}
          >
            Log out
          </button>
        </div>
      </aside>

      <main className="mv-main" onClick={() => drawerOpen && setDrawerOpen(false)}>
        <Outlet />
      </main>
    </div>
  );
}

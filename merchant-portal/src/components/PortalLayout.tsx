import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../auth/authContext";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview" },
  { to: "/catalog", label: "Catalog & Ingestion" },
  { to: "/integrations", label: "Integrations" },
  { to: "/exports", label: "Exports" },
  { to: "/support", label: "Support" },
];

export function PortalLayout({ children }: { children: ReactNode }) {
  const { logout } = useAuth();

  return (
    <div className="portal-shell">
      <aside className="portal-nav" aria-label="Merchant portal navigation">
        <div className="portal-brand">FashXStudio Merchant</div>
        <nav className="portal-nav-links">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                isActive ? "portal-nav-link active" : "portal-nav-link"
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            void logout();
          }}
        >
          Sign out
        </button>
      </aside>
      <div className="portal-main">{children}</div>
    </div>
  );
}

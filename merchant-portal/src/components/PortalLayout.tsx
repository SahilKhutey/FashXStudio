import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { getActiveMerchant, setActiveMerchant } from "../api/client";
import { getMemberships } from "../api/memberships";
import { useAuth } from "../auth/authContext";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview" },
  { to: "/catalog", label: "Catalog & Ingestion" },
  { to: "/integrations", label: "Integrations" },
  { to: "/exports", label: "Exports" },
  { to: "/support", label: "Support" },
];

export function PortalLayout({ children }: { children: ReactNode }) {
  const { logout, user } = useAuth();
  const queryClient = useQueryClient();
  const [selectedMerchantId, setSelectedMerchantId] = useState<string | null>(
    () => getActiveMerchant(),
  );
  const [logoutError, setLogoutError] = useState<string | null>(null);

  const membershipsQuery = useQuery({
    queryKey: ["merchant-memberships"],
    queryFn: getMemberships,
    staleTime: 60_000,
  });

  const memberships = membershipsQuery.data ?? [];

  useEffect(() => {
    if (!membershipsQuery.data) return;

    const validIds = new Set(membershipsQuery.data.map((m) => m.merchant_id));
    if (selectedMerchantId && validIds.has(selectedMerchantId)) {
      setActiveMerchant(selectedMerchantId);
      return;
    }

    if (membershipsQuery.data.length === 1) {
      const onlyId = membershipsQuery.data[0].merchant_id;
      setActiveMerchant(onlyId);
      setSelectedMerchantId(onlyId);
      return;
    }

    // Clear stale or revoked merchant selection without auto-guessing across tenants.
    setActiveMerchant(null);
    if (selectedMerchantId !== null) {
      setSelectedMerchantId(null);
      queryClient.removeQueries({
        predicate: (q) => q.queryKey[0] !== "merchant-memberships",
      });
    }
  }, [membershipsQuery.data, queryClient, selectedMerchantId]);

  const handleMerchantChange = (nextId: string) => {
    const normalized = nextId || null;
    setActiveMerchant(normalized);
    setSelectedMerchantId(normalized);
    queryClient.removeQueries({
      predicate: (q) => q.queryKey[0] !== "merchant-memberships",
    });
  };

  const handleLogout = async () => {
    setLogoutError(null);
    try {
      await logout();
    } catch (err: unknown) {
      setLogoutError(
        err instanceof Error ? err.message : "Unable to sign out right now.",
      );
    }
  };

  const operatorEmail =
    typeof user?.profile?.email === "string" ? user.profile.email : null;

  let mainContent: ReactNode = children;
  if (membershipsQuery.isLoading) {
    mainContent = <p>Loading merchant workspaces...</p>;
  } else if (membershipsQuery.isError) {
    mainContent = (
      <section className="portal-error-state" role="alert">
        <h1>Unable to load merchant workspaces</h1>
        <p>Please check your connection and try again.</p>
        <button
          type="button"
          onClick={() => {
            void membershipsQuery.refetch();
          }}
        >
          Try again
        </button>
      </section>
    );
  } else if (memberships.length === 0) {
    mainContent = (
      <section className="portal-error-state" role="alert">
        <h1>No merchant workspace assigned</h1>
        <p>
          Your account does not have an active merchant membership yet. Contact
          FashXStudio support to request access.
        </p>
      </section>
    );
  } else if (!selectedMerchantId) {
    mainContent = (
      <section className="portal-error-state">
        <h1>Select a merchant workspace</h1>
        <p>Choose an active merchant from the sidebar to continue.</p>
      </section>
    );
  }

  return (
    <div className="portal-shell">
      <aside className="portal-nav" aria-label="Merchant portal navigation">
        <div className="portal-brand">FashXStudio Merchant</div>
        {memberships.length > 1 ? (
          <label className="portal-merchant-picker">
            <span>Workspace</span>
            <select
              aria-label="Active merchant"
              value={selectedMerchantId ?? ""}
              onChange={(e) => handleMerchantChange(e.target.value)}
            >
              <option value="">Select merchant...</option>
              {memberships.map((m) => (
                <option key={m.merchant_id} value={m.merchant_id}>
                  {m.merchant_name} ({m.role})
                </option>
              ))}
            </select>
          </label>
        ) : memberships.length === 1 ? (
          <div className="portal-merchant-single">
            {memberships[0].merchant_name}
          </div>
        ) : null}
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
        {operatorEmail ? (
          <div className="portal-operator-email">{operatorEmail}</div>
        ) : null}
        {logoutError ? <p role="alert">{logoutError}</p> : null}
        <button
          type="button"
          className="secondary"
          onClick={() => {
            void handleLogout();
          }}
        >
          Sign out
        </button>
      </aside>
      <div className="portal-main">{mainContent}</div>
    </div>
  );
}

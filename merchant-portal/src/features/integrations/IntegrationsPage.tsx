import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  connectShopifyStore,
  disconnectShopifyStore,
  getDashboardIntegrations,
  listCommerceConnections,
  triggerShopifySync,
} from "./api";

export function IntegrationsPage() {
  const qc = useQueryClient();
  const [shopDomain, setShopDomain] = useState("");
  const [syncMode, setSyncMode] = useState<"FULL" | "INCREMENTAL">("INCREMENTAL");
  const [feedback, setFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ["merchant-dashboard", "integrations"],
    queryFn: getDashboardIntegrations,
  });

  const connectionsQuery = useQuery({
    queryKey: ["merchant-commerce", "connections"],
    queryFn: listCommerceConnections,
  });

  const connectMutation = useMutation({
    mutationFn: (domain: string) => connectShopifyStore(domain),
    onSuccess: async () => {
      setShopDomain("");
      setFeedback({
        kind: "ok",
        text: "Shopify connection created (PENDING verification and OAuth token setup).",
      });
      await qc.invalidateQueries({ queryKey: ["merchant-commerce", "connections"] });
    },
    onError: (err: unknown) => {
      setFeedback({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to connect Shopify store.",
      });
    },
  });

  const syncMutation = useMutation({
    mutationFn: (mode: "FULL" | "INCREMENTAL") => triggerShopifySync(mode),
    onSuccess: (res) => {
      setFeedback({
        kind: "ok",
        text: `Sync queued (${res.sync_mode}, status: ${res.status}).`,
      });
    },
    onError: (err: unknown) => {
      setFeedback({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to trigger sync.",
      });
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: disconnectShopifyStore,
    onSuccess: async () => {
      setFeedback({ kind: "ok", text: "Shopify connection disconnected." });
      await qc.invalidateQueries({ queryKey: ["merchant-commerce", "connections"] });
    },
    onError: (err: unknown) => {
      setFeedback({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to disconnect Shopify store.",
      });
    },
  });

  const handleConnect = (e: FormEvent) => {
    e.preventDefault();
    const normalized = shopDomain.trim().toLowerCase().replace(/\.+$/, "");
    if (!/^[a-z0-9][a-z0-9-]*\.myshopify\.com$/.test(normalized)) {
      setFeedback({
        kind: "err",
        text: "Enter a valid store domain like brand-store.myshopify.com.",
      });
      return;
    }
    setFeedback(null);
    connectMutation.mutate(normalized);
  };

  return (
    <main>
      <header className="page-header">
        <div>
          <h1>Integrations</h1>
          <p>Manage authorized catalog sources and Shopify store syncs.</p>
        </div>
      </header>

      {feedback ? (
        <div
          className={feedback.kind === "ok" ? "alert-success" : "alert-error"}
          role={feedback.kind === "ok" ? "status" : "alert"}
          style={{ marginBottom: 16 }}
        >
          {feedback.text}
        </div>
      ) : null}

      <section className="panel-card">
        <h2>Connect Shopify Store</h2>
        <form className="form-row" onSubmit={handleConnect}>
          <label style={{ flex: 1, minWidth: 260 }}>
            Shop domain
            <input
              value={shopDomain}
              onChange={(e) => setShopDomain(e.target.value)}
              placeholder="brand-store.myshopify.com"
            />
          </label>
          <button type="submit" disabled={connectMutation.isPending}>
            {connectMutation.isPending ? "Connecting..." : "Connect store"}
          </button>
        </form>
      </section>

      <section className="panel-card">
        <h2>Commerce Connections</h2>
        {connectionsQuery.isLoading ? <p>Loading connections...</p> : null}
        {connectionsQuery.isError ? (
          <div className="alert-error" role="alert">
            Unable to load commerce connections.
          </div>
        ) : null}
        {!connectionsQuery.isError &&
        connectionsQuery.data &&
        connectionsQuery.data.length > 0 ? (
          <>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Shop Domain</th>
                  <th>Status</th>
                  <th>API Version</th>
                  <th>Last Synced</th>
                </tr>
              </thead>
              <tbody>
                {connectionsQuery.data.map((conn) => (
                  <tr key={conn.id}>
                    <td>{conn.provider}</td>
                    <td>{conn.shop_domain}</td>
                    <td>
                      <span className="status-badge">{conn.status}</span>
                    </td>
                    <td>{conn.api_version}</td>
                    <td>
                      {conn.last_synced_at
                        ? new Date(conn.last_synced_at).toLocaleString()
                        : "Never"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="form-row" style={{ marginTop: 14 }}>
              <label>
                Sync mode
                <select
                  value={syncMode}
                  onChange={(e) =>
                    setSyncMode(e.target.value as "FULL" | "INCREMENTAL")
                  }
                >
                  <option value="INCREMENTAL">Incremental</option>
                  <option value="FULL">Full</option>
                </select>
              </label>
              <button
                type="button"
                disabled={
                  syncMutation.isPending ||
                  !connectionsQuery.data.some(
                    (c) => c.provider === "shopify" && c.status === "ACTIVE",
                  )
                }
                onClick={() => syncMutation.mutate(syncMode)}
              >
                {syncMutation.isPending ? "Queueing..." : "Trigger Shopify Sync"}
              </button>
              <button
                type="button"
                className="danger"
                disabled={
                  disconnectMutation.isPending ||
                  !connectionsQuery.data.some(
                    (c) => c.provider === "shopify" && c.status !== "DISCONNECTED",
                  )
                }
                onClick={() => {
                  if (
                    window.confirm(
                      "Disconnect your Shopify store integration?",
                    )
                  ) {
                    disconnectMutation.mutate();
                  }
                }}
              >
                Disconnect
              </button>
            </div>
            {!connectionsQuery.data.some(
              (c) => c.provider === "shopify" && c.status === "ACTIVE",
            ) ? (
              <p>
                Sync is enabled once the Shopify connection status is ACTIVE.
              </p>
            ) : null}
          </>
        ) : !connectionsQuery.isLoading && !connectionsQuery.isError ? (
          <p>No commerce connections configured yet.</p>
        ) : null}
      </section>

      <section className="panel-card">
        <h2>Registered Catalog Sources</h2>
        {sourcesQuery.isLoading ? <p>Loading sources...</p> : null}
        {sourcesQuery.isError ? (
          <div className="alert-error" role="alert">
            Unable to load registered catalog sources.
          </div>
        ) : null}
        {!sourcesQuery.isError &&
        sourcesQuery.data &&
        sourcesQuery.data.sources.length > 0 ? (
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {sourcesQuery.data.sources.map((src) => (
                <tr key={src.id}>
                  <td>{src.name}</td>
                  <td>{src.source_type}</td>
                  <td>
                    <span className="status-badge">{src.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : !sourcesQuery.isLoading && !sourcesQuery.isError ? (
          <p>No authorized catalog sources registered yet.</p>
        ) : null}
      </section>
    </main>
  );
}

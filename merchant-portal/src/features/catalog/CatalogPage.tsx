import { useQuery } from "@tanstack/react-query";
import {
  getCatalogSummary,
  getImageSummary,
  getIngestionSummary,
} from "./api";

export function CatalogPage() {
  const catalogQuery = useQuery({
    queryKey: ["merchant-dashboard", "catalog"],
    queryFn: getCatalogSummary,
    staleTime: 30_000,
  });
  const imagesQuery = useQuery({
    queryKey: ["merchant-dashboard", "images"],
    queryFn: getImageSummary,
    staleTime: 30_000,
  });
  const ingestionQuery = useQuery({
    queryKey: ["merchant-dashboard", "ingestion"],
    queryFn: () => getIngestionSummary(20),
    staleTime: 30_000,
  });

  const hasError =
    catalogQuery.isError || imagesQuery.isError || ingestionQuery.isError;
  const isLoading =
    catalogQuery.isLoading || imagesQuery.isLoading || ingestionQuery.isLoading;

  return (
    <main>
      <header className="page-header">
        <div>
          <h1>Catalog &amp; Ingestion</h1>
          <p>Inspect product sync health, image readiness, and recent runs.</p>
        </div>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            void catalogQuery.refetch();
            void imagesQuery.refetch();
            void ingestionQuery.refetch();
          }}
        >
          Refresh
        </button>
      </header>

      {isLoading ? <p>Loading catalog metrics...</p> : null}
      {hasError ? (
        <div className="alert-error" role="alert">
          Unable to load one or more catalog health panels. Check your session
          and retry.
        </div>
      ) : null}

      {catalogQuery.data ? (
        <section className="metric-grid" aria-label="Catalog product totals">
          <div className="metric-card">
            <h3>Total Products</h3>
            <strong>{catalogQuery.data.total_products}</strong>
          </div>
          <div className="metric-card">
            <h3>Active Products</h3>
            <strong>{catalogQuery.data.active_products}</strong>
          </div>
          <div className="metric-card">
            <h3>Inactive Products</h3>
            <strong>{catalogQuery.data.inactive_products}</strong>
          </div>
        </section>
      ) : null}

      {imagesQuery.data ? (
        <section className="panel-card">
          <h2>Image Asset Health</h2>
          <div className="metric-grid" style={{ marginBottom: 0 }}>
            <div className="metric-card">
              <h3>Total Images</h3>
              <strong>{imagesQuery.data.total_images}</strong>
            </div>
            <div className="metric-card">
              <h3>Ready</h3>
              <strong>{imagesQuery.data.ready_images}</strong>
            </div>
            <div className="metric-card">
              <h3>Pending</h3>
              <strong>{imagesQuery.data.pending_images}</strong>
            </div>
            <div className="metric-card">
              <h3>Blocked</h3>
              <strong>{imagesQuery.data.blocked_images}</strong>
            </div>
            <div className="metric-card">
              <h3>Failed</h3>
              <strong>{imagesQuery.data.failed_images}</strong>
            </div>
          </div>
        </section>
      ) : null}

      <section className="panel-card">
        <h2>Recent Ingestion Runs</h2>
        {ingestionQuery.data && ingestionQuery.data.runs.length > 0 ? (
          <table className="data-table">
            <thead>
              <tr>
                <th>Run ID</th>
                <th>Status</th>
                <th>Fetched</th>
                <th>Inserted</th>
                <th>Updated</th>
                <th>Rejected</th>
                <th>Started</th>
              </tr>
            </thead>
            <tbody>
              {ingestionQuery.data.runs.map((run) => (
                <tr key={run.run_id}>
                  <td>{run.run_id.slice(0, 8)}</td>
                  <td>
                    <span className="status-badge">{run.status}</span>
                  </td>
                  <td>{run.fetched}</td>
                  <td>{run.inserted}</td>
                  <td>{run.updated}</td>
                  <td>{run.rejected}</td>
                  <td>{new Date(run.started_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : !ingestionQuery.isLoading && !ingestionQuery.isError ? (
          <p>No ingestion runs recorded yet.</p>
        ) : null}
      </section>
    </main>
  );
}

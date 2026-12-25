import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getOverview } from "./api";

type MetricCardProps = {
  title: string;
  value: string | number;
  description?: string;
};

function MetricCard({ title, value, description }: MetricCardProps) {
  return (
    <section className="metric-card">
      <h3>{title}</h3>
      <strong>{value}</strong>
      {description ? <p>{description}</p> : null}
    </section>
  );
}

function dateString(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function DashboardPage() {
  const [days, setDays] = useState(30);
  const filters = useMemo(() => {
    const end = new Date();
    const start = new Date(end);
    start.setDate(start.getDate() - Math.max(0, days - 1));
    return {
      start_date: dateString(start),
      end_date: dateString(end),
      timezone: "Asia/Kolkata",
    };
  }, [days]);

  const query = useQuery({
    queryKey: ["merchant-dashboard", "overview", filters],
    queryFn: () => getOverview(filters),
    staleTime: 30_000,
    retry: 1,
  });

  const data = query.data;

  return (
    <main>
      <header className="page-header">
        <div>
          <h1>Overview</h1>
          <p>Monitor your FashXStudio merchant integration.</p>
        </div>
        <label>
          Reporting period
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={1}>Today</option>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
        </label>
      </header>

      {query.isLoading ? <p>Loading merchant dashboard...</p> : null}
      {query.isError ? (
        <section className="alert-error" role="alert">
          <p>Unable to load dashboard data.</p>
          <button
            type="button"
            onClick={() => {
              void query.refetch();
            }}
          >
            Retry
          </button>
        </section>
      ) : null}

      {!query.isLoading && !query.isError && !data ? (
        <p>Dashboard data is unavailable.</p>
      ) : null}

      {!query.isError && data ? (
        <section className="metric-grid">
        <MetricCard
          title="Active products"
          value={data.active_products}
          description={`Out of ${data.total_products} total`}
        />
        <MetricCard title="Ingestion failures" value={data.ingestion_failures} />
        <MetricCard
          title="Images ready"
          value={
            data.image_assets_processed === null
              ? "Unavailable"
              : data.image_assets_processed
          }
          description={
            data.image_assets_failed === null
              ? undefined
              : `${data.image_assets_failed} failed`
          }
        />
        <MetricCard title="VTO jobs" value={data.vto_jobs} />
        <MetricCard title="Successful VTO" value={data.vto_successful} />
        <MetricCard title="Failed VTO" value={data.vto_failed} />
        <MetricCard
          title="Average completion"
          value={
            data.average_completion_seconds === null
              ? "Unavailable"
              : `${data.average_completion_seconds.toFixed(1)} sec`
          }
        />
        <MetricCard
          title="Product CTR"
          value={
            data.product_ctr === null
              ? "Unavailable"
              : `${(data.product_ctr * 100).toFixed(2)}%`
          }
        />
        <MetricCard
          title="Estimated cost"
          value={
            data.estimated_cost === null
              ? "Unavailable"
              : `${data.currency ?? ""} ${data.estimated_cost}`
          }
        />
        </section>
      ) : null}
    </main>
  );
}

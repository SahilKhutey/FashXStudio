import { useState, type FormEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  createExport,
  getExportDownloadUrl,
  getExportStatus,
  type ExportStatusResponse,
  type ExportType,
} from "./api";

function isoDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

function isSafeDownloadUrl(url: string): boolean {
  if (url.startsWith("/")) return !url.startsWith("//");
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

export function ExportsPage() {
  const [exportType, setExportType] = useState<ExportType>("overview");
  const [startDate, setStartDate] = useState(isoDaysAgo(30));
  const [endDate, setEndDate] = useState(isoDaysAgo(0));
  const [created, setCreated] = useState<ExportStatusResponse | null>(null);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: () =>
      createExport({
        export_type: exportType,
        start_date: startDate,
        end_date: endDate,
        timezone: "Asia/Kolkata",
      }),
    onSuccess: (res) => {
      setCreated(res);
      setDownloadUrl(null);
      setErrorMsg(null);
    },
    onError: (err: unknown) => {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to generate export.",
      );
    },
  });

  const handleCheckAndDownload = async () => {
    if (!created) return;
    setErrorMsg(null);
    try {
      const latest = await getExportStatus(created.id);
      setCreated(latest);
      if (latest.status === "COMPLETED") {
        const res = await getExportDownloadUrl(latest.id);
        if (!isSafeDownloadUrl(res.download_url)) {
          setDownloadUrl(null);
          setErrorMsg("Export download URL was rejected as unsafe.");
          return;
        }
        setDownloadUrl(res.download_url);
      } else {
        setDownloadUrl(null);
        setErrorMsg(`Export is not ready for download (status: ${latest.status}).`);
      }
    } catch (err: unknown) {
      setErrorMsg(
        err instanceof Error ? err.message : "Unable to fetch export download.",
      );
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!startDate || !endDate || startDate > endDate) {
      setErrorMsg("Start date must be on or before end date.");
      return;
    }
    setErrorMsg(null);
    createMutation.mutate();
  };

  return (
    <main>
      <header className="page-header">
        <div>
          <h1>Exports</h1>
          <p>Generate formula-safe, expiring CSV reports for your merchant data.</p>
        </div>
      </header>

      {errorMsg ? (
        <div className="alert-error" role="alert" style={{ marginBottom: 16 }}>
          {errorMsg}
        </div>
      ) : null}

      <section className="panel-card">
        <h2>Create CSV Export</h2>
        <form className="form-row" onSubmit={handleSubmit}>
          <label>
            Report type
            <select
              value={exportType}
              onChange={(e) => {
                setExportType(e.target.value as ExportType);
                setDownloadUrl(null);
              }}
            >
              <option value="overview">Overview</option>
              <option value="catalog">Catalog</option>
              <option value="vto">Virtual Try-On</option>
              <option value="engagement">Engagement</option>
              <option value="usage">Usage &amp; Cost</option>
            </select>
          </label>
          <label>
            Start date
            <input
              type="date"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value);
                setDownloadUrl(null);
              }}
            />
          </label>
          <label>
            End date
            <input
              type="date"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setDownloadUrl(null);
              }}
            />
          </label>
          <button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? "Generating..." : "Generate CSV"}
          </button>
        </form>
      </section>

      {created ? (
        <section className="panel-card">
          <h2>Latest Export</h2>
          <p>
            ID: <code>{created.id}</code> · Type: <strong>{created.export_type}</strong> ·
            Status: <span className="status-badge">{created.status}</span>
          </p>
          {created.row_count !== null ? <p>Rows: {created.row_count}</p> : null}
          <div className="form-row">
            <button
              type="button"
              onClick={() => {
                void handleCheckAndDownload();
              }}
            >
              Prepare Download Link
            </button>
            {downloadUrl ? (
              <a href={downloadUrl} target="_blank" rel="noreferrer noopener">
                Download CSV
              </a>
            ) : null}
          </div>
        </section>
      ) : null}
    </main>
  );
}

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createSupportTicket,
  listSupportTickets,
  type SupportCategory,
  type SupportSeverity,
} from "./api";

export function SupportPage() {
  const qc = useQueryClient();
  const [category, setCategory] = useState<SupportCategory>("catalog");
  const [severity, setSeverity] = useState<SupportSeverity>("medium");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [jobReference, setJobReference] = useState("");
  const [feedback, setFeedback] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  const ticketsQuery = useQuery({
    queryKey: ["merchant-dashboard", "support"],
    queryFn: listSupportTickets,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      createSupportTicket({
        category,
        severity,
        title: title.trim(),
        description: description.trim(),
        job_reference: jobReference.trim() || undefined,
      }),
    onSuccess: async () => {
      setTitle("");
      setDescription("");
      setJobReference("");
      setFeedback({ kind: "ok", text: "Support ticket submitted." });
      await qc.invalidateQueries({ queryKey: ["merchant-dashboard", "support"] });
    },
    onError: (err: unknown) => {
      setFeedback({
        kind: "err",
        text: err instanceof Error ? err.message : "Failed to submit ticket.",
      });
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (title.trim().length < 3 || description.trim().length < 10) {
      setFeedback({
        kind: "err",
        text: "Provide a title (3+ chars) and description (10+ chars).",
      });
      return;
    }
    setFeedback(null);
    createMutation.mutate();
  };

  return (
    <main>
      <header className="page-header">
        <div>
          <h1>Support</h1>
          <p>Report catalog, ingestion, VTO, billing, or access issues.</p>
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
        <h2>Open a Ticket</h2>
        <form className="form-grid" onSubmit={handleSubmit}>
          <div className="form-row">
            <label style={{ flex: 1 }}>
              Category
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as SupportCategory)}
              >
                <option value="catalog">Catalog</option>
                <option value="ingestion">Ingestion</option>
                <option value="vto">Virtual Try-On</option>
                <option value="billing">Billing</option>
                <option value="access">Access</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label style={{ flex: 1 }}>
              Severity
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value as SupportSeverity)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </label>
          </div>
          <label>
            Title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Summary of issue"
              maxLength={200}
            />
          </label>
          <label>
            Description
            <textarea
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what happened and how to reproduce it"
              maxLength={4000}
            />
          </label>
          <label>
            Job / Reference ID (optional)
            <input
              value={jobReference}
              onChange={(e) => setJobReference(e.target.value)}
              placeholder="Optional reference"
              maxLength={128}
            />
          </label>
          <div>
            <button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? "Submitting..." : "Submit Ticket"}
            </button>
          </div>
        </form>
      </section>

      <section className="panel-card">
        <h2>Your Tickets</h2>
        {ticketsQuery.isLoading ? <p>Loading tickets...</p> : null}
        {ticketsQuery.isError ? (
          <div className="alert-error" role="alert">
            Unable to load support tickets.
          </div>
        ) : null}
        {!ticketsQuery.isError &&
        ticketsQuery.data &&
        ticketsQuery.data.length > 0 ? (
          <table className="data-table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Category</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {ticketsQuery.data.map((ticket) => (
                <tr key={ticket.id}>
                  <td>{ticket.title}</td>
                  <td>{ticket.category}</td>
                  <td>{ticket.severity}</td>
                  <td>
                    <span className="status-badge">{ticket.status}</span>
                  </td>
                  <td>{new Date(ticket.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : !ticketsQuery.isLoading && !ticketsQuery.isError ? (
          <p>No support tickets submitted yet.</p>
        ) : null}
      </section>
    </main>
  );
}

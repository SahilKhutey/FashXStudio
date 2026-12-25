import { request } from "../../api/client";

export type SupportCategory =
  | "catalog"
  | "ingestion"
  | "vto"
  | "billing"
  | "access"
  | "other";

export type SupportSeverity = "low" | "medium" | "high" | "critical";

export type SupportTicketCreate = {
  category: SupportCategory;
  severity: SupportSeverity;
  title: string;
  description: string;
  job_reference?: string;
};

export type SupportTicket = {
  id: string;
  merchant_id: string;
  category: string;
  severity: string;
  title: string;
  status: string;
  created_at: string;
};

export function listSupportTickets() {
  return request<SupportTicket[]>("/api/v1/merchant/dashboard/support");
}

export function createSupportTicket(payload: SupportTicketCreate) {
  return request<SupportTicket>("/api/v1/merchant/dashboard/support", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

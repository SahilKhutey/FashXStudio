import { request } from "../../api/client";

export type ExportType = "overview" | "catalog" | "vto" | "usage" | "engagement";

export type ExportCreateRequest = {
  export_type: ExportType;
  start_date: string;
  end_date: string;
  timezone: string;
};

export type ExportStatusResponse = {
  id: string;
  merchant_id: string;
  export_type: string;
  status: string;
  row_count: number | null;
  expires_at: string | null;
  created_at: string;
};

export function createExport(payload: ExportCreateRequest) {
  return request<ExportStatusResponse>("/api/v1/merchant/dashboard/exports", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getExportStatus(exportId: string) {
  return request<ExportStatusResponse>(
    `/api/v1/merchant/dashboard/exports/${encodeURIComponent(exportId)}`,
  );
}

export function getExportDownloadUrl(exportId: string) {
  return request<{ download_url: string }>(
    `/api/v1/merchant/dashboard/exports/${encodeURIComponent(exportId)}/download`,
  );
}

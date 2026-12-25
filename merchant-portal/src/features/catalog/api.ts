import { request } from "../../api/client";

export type CatalogStatusSummary = {
  merchant_id: string;
  total_products: number;
  active_products: number;
  inactive_products: number;
  last_updated_at: string | null;
};

export type ImageStatusSummary = {
  merchant_id: string;
  total_images: number;
  ready_images: number;
  failed_images: number;
  pending_images: number;
  blocked_images: number;
};

export type IngestionRunItem = {
  run_id: string;
  source_id: string;
  status: string;
  fetched: number;
  inserted: number;
  updated: number;
  rejected: number;
  started_at: string;
  finished_at: string | null;
};

export type IngestionSummary = {
  merchant_id: string;
  runs: IngestionRunItem[];
  total: number;
};

export function getCatalogSummary() {
  return request<CatalogStatusSummary>("/api/v1/merchant/dashboard/catalog");
}

export function getImageSummary() {
  return request<ImageStatusSummary>("/api/v1/merchant/dashboard/images");
}

export function getIngestionSummary(limit = 20) {
  return request<IngestionSummary>(
    `/api/v1/merchant/dashboard/ingestion?limit=${limit}`,
  );
}

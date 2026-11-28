import { request } from "../../api/client";

export type Overview = {
  merchant_id: string;
  reporting_window: {
    start_date: string;
    end_date: string;
    timezone: string;
  };
  total_products: number;
  active_products: number;
  ingestion_runs: number;
  ingestion_failures: number;
  image_assets_processed: number | null;
  image_assets_failed: number | null;
  vto_jobs: number;
  vto_successful: number;
  vto_failed: number;
  vto_pending: number;
  average_completion_seconds: number | null;
  p50_completion_seconds: number | null;
  p95_completion_seconds: number | null;
  product_impressions: number;
  product_clicks: number;
  product_ctr: number | null;
  usage_units: string | null;
  estimated_cost: string | null;
  invoiced_cost: string | null;
  currency: string | null;
  computed_at: string;
};

export function getOverview(filters: {
  start_date: string;
  end_date: string;
  timezone: string;
}) {
  const params = new URLSearchParams(filters);
  return request<Overview>(`/api/v1/merchant/dashboard/overview?${params}`);
}

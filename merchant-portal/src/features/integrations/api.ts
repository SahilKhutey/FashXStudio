import { request } from "../../api/client";

export type DashboardSourceItem = {
  id: string;
  name: string;
  source_type: string;
  status: string;
};

export type DashboardIntegrationsResponse = {
  merchant_id: string;
  sources: DashboardSourceItem[];
};

export type CommerceConnection = {
  id: string;
  merchant_id: string;
  provider: string;
  shop_domain: string;
  status: string;
  granted_scopes: string[];
  api_version: string;
  last_synced_at: string | null;
  last_webhook_at: string | null;
};

export type SyncCheckpointResponse = {
  id: string;
  integration_id: string;
  sync_mode: string;
  status: string;
  fetched_count: number;
  accepted_count: number;
  rejected_count: number;
  failed_count: number;
  started_at: string;
};

export function getDashboardIntegrations() {
  return request<DashboardIntegrationsResponse>(
    "/api/v1/merchant/dashboard/integrations",
  );
}

export function listCommerceConnections() {
  return request<CommerceConnection[]>("/api/v1/merchant/commerce/connections");
}

export function connectShopifyStore(shopDomain: string) {
  return request<CommerceConnection>(
    "/api/v1/merchant/commerce/shopify/connect",
    {
      method: "POST",
      body: JSON.stringify({ shop_domain: shopDomain }),
    },
  );
}

export function triggerShopifySync(mode: "FULL" | "INCREMENTAL") {
  return request<SyncCheckpointResponse>(
    "/api/v1/merchant/commerce/shopify/sync",
    {
      method: "POST",
      body: JSON.stringify({ mode }),
    },
  );
}

export function disconnectShopifyStore() {
  return request<void>("/api/v1/merchant/commerce/shopify/connection", {
    method: "DELETE",
  });
}

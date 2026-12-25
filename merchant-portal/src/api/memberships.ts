import { request } from "./client";

export type MerchantMembershipSummary = {
  merchant_id: string;
  merchant_name: string;
  role: string;
};

export function getMemberships() {
  return request<MerchantMembershipSummary[]>(
    "/api/v1/merchant/dashboard/memberships",
  );
}

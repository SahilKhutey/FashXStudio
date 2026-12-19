export type ApiError = {
  code?: string;
  message: string;
  request_id?: string;
};

export class ApiRequestError extends Error {
  constructor(
    message: string,
    public status: number,
    public code?: string,
    public requestId?: string,
  ) {
    super(message);
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(
  /\/+$/,
  "",
);

let accessTokenProvider: (() => Promise<string | null>) | null = null;
let activeMerchantId: string | null = null;

export function configureApiAuth(provider: () => Promise<string | null>) {
  accessTokenProvider = provider;
}

export function setActiveMerchant(id: string | null) {
  activeMerchantId = id;
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await accessTokenProvider?.();
  if (!token) {
    throw new ApiRequestError("Authentication required", 401);
  }

  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${token}`);
  headers.set("Accept", "application/json");
  if (activeMerchantId) {
    headers.set("X-Merchant-ID", activeMerchantId);
  }
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${API_BASE}${normalizedPath}`, {
    ...init,
    headers,
    credentials: "omit",
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const errObj = body?.error ?? body?.detail ?? {};
    const msg =
      typeof errObj === "string"
        ? errObj
        : errObj?.message ?? "Request failed";
    const code = typeof errObj === "object" && errObj !== null ? errObj.code : undefined;
    const requestId =
      typeof errObj === "object" && errObj !== null ? errObj.request_id : undefined;
    throw new ApiRequestError(msg, response.status, code, requestId);
  }
  return body as T;
}

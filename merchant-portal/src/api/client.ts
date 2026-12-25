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

export function resolveApiBaseUrl(
  raw: string | undefined = import.meta.env.VITE_API_BASE_URL,
  allowInsecureLocal: boolean = Boolean(import.meta.env.DEV),
): string {
  const value = (raw || "http://localhost:8000").trim().replace(/\/+$/, "");
  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new ApiRequestError("Merchant portal API URL is invalid.", 0, "invalid_api_url");
  }
  const isLocal =
    parsed.hostname === "localhost" ||
    parsed.hostname === "127.0.0.1" ||
    parsed.hostname === "[::1]";
  if (parsed.protocol !== "https:" && !(parsed.protocol === "http:" && (allowInsecureLocal || isLocal))) {
    throw new ApiRequestError(
      "Merchant portal API URL must use HTTPS in production.",
      0,
      "insecure_api_url",
    );
  }
  if (parsed.username || parsed.password) {
    throw new ApiRequestError(
      "Merchant portal API URL must not contain embedded credentials.",
      0,
      "invalid_api_url",
    );
  }
  return value;
}

const API_BASE_RAW = import.meta.env.VITE_API_BASE_URL;

const ACTIVE_MERCHANT_STORAGE_KEY = "fashx.activeMerchantId";

function readStoredMerchantId(): string | null {
  try {
    return typeof window !== "undefined"
      ? window.sessionStorage.getItem(ACTIVE_MERCHANT_STORAGE_KEY)
      : null;
  } catch {
    return null;
  }
}

let accessTokenProvider: (() => Promise<string | null>) | null = null;
let activeMerchantId: string | null = readStoredMerchantId();

export function configureApiAuth(provider: () => Promise<string | null>) {
  accessTokenProvider = provider;
}

export function getActiveMerchant(): string | null {
  return activeMerchantId;
}

export function setActiveMerchant(id: string | null) {
  activeMerchantId = id;
  try {
    if (typeof window !== "undefined") {
      if (id) {
        window.sessionStorage.setItem(ACTIVE_MERCHANT_STORAGE_KEY, id);
      } else {
        window.sessionStorage.removeItem(ACTIVE_MERCHANT_STORAGE_KEY);
      }
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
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

  const apiBase = resolveApiBaseUrl(API_BASE_RAW);
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${apiBase}${normalizedPath}`, {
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

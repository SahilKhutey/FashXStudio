import { UserManager, WebStorageStateStore } from "oidc-client-ts";

let cachedManager: UserManager | null = null;

export function assertSafeOidcUrl(
  raw: string,
  label: string,
  allowInsecureLocal: boolean = Boolean(import.meta.env.DEV),
): string {
  const trimmed = raw.trim();
  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error(`${label} is not a valid URL.`);
  }
  const isLocal =
    parsed.hostname === "localhost" ||
    parsed.hostname === "127.0.0.1" ||
    parsed.hostname === "[::1]";
  if (
    parsed.protocol !== "https:" &&
    !(parsed.protocol === "http:" && (allowInsecureLocal || isLocal))
  ) {
    throw new Error(`${label} must use HTTPS outside local development.`);
  }
  if (parsed.username || parsed.password) {
    throw new Error(`${label} must not contain embedded credentials.`);
  }
  return trimmed;
}

export function isOidcConfigured(): boolean {
  return Boolean(
    import.meta.env.VITE_OIDC_AUTHORITY &&
      import.meta.env.VITE_OIDC_CLIENT_ID &&
      import.meta.env.VITE_OIDC_REDIRECT_URI,
  );
}

export function createOidcUserManager(): UserManager {
  if (cachedManager) {
    return cachedManager;
  }

  const issuerRaw = import.meta.env.VITE_OIDC_AUTHORITY;
  const clientId = import.meta.env.VITE_OIDC_CLIENT_ID;
  const redirectUriRaw = import.meta.env.VITE_OIDC_REDIRECT_URI;
  const postLogoutRaw =
    import.meta.env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI ||
    `${window.location.origin}/login`;

  if (!issuerRaw || !clientId || !redirectUriRaw) {
    throw new Error("Merchant OIDC authentication is not configured");
  }

  const issuer = assertSafeOidcUrl(issuerRaw, "OIDC authority");
  const redirectUri = assertSafeOidcUrl(redirectUriRaw, "OIDC redirect URI");
  const postLogoutRedirectUri = assertSafeOidcUrl(
    postLogoutRaw,
    "OIDC post-logout redirect URI",
  );

  cachedManager = new UserManager({
    authority: issuer,
    client_id: clientId,
    redirect_uri: redirectUri,
    post_logout_redirect_uri: postLogoutRedirectUri,
    response_type: "code",
    scope: "openid profile email",
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
    automaticSilentRenew: false,
    monitorSession: false,
  });

  return cachedManager;
}

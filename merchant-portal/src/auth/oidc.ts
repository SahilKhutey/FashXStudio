import { UserManager, WebStorageStateStore } from "oidc-client-ts";

let cachedManager: UserManager | null = null;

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

  const issuer = import.meta.env.VITE_OIDC_AUTHORITY;
  const clientId = import.meta.env.VITE_OIDC_CLIENT_ID;
  const redirectUri = import.meta.env.VITE_OIDC_REDIRECT_URI;
  const postLogoutRedirectUri =
    import.meta.env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI ||
    `${window.location.origin}/login`;

  if (!issuer || !clientId || !redirectUri) {
    throw new Error("Merchant OIDC authentication is not configured");
  }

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

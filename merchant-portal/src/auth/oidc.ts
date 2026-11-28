import { UserManager, WebStorageStateStore } from "oidc-client-ts";

export function createOidcUserManager() {
  const issuer = import.meta.env.VITE_OIDC_AUTHORITY;
  const clientId = import.meta.env.VITE_OIDC_CLIENT_ID;
  const redirectUri = import.meta.env.VITE_OIDC_REDIRECT_URI;

  if (!issuer || !clientId || !redirectUri) {
    throw new Error("Merchant OIDC authentication is not configured");
  }

  return new UserManager({
    authority: issuer,
    client_id: clientId,
    redirect_uri: redirectUri,
    response_type: "code",
    scope: "openid profile email",
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
    automaticSilentRenew: false,
    monitorSession: false,
  });
}

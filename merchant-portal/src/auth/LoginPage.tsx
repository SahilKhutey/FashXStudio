import { useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "./authContext";

export function LoginPage() {
  const { isConfigured, isAuthenticated, error, login } = useAuth();
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  if (isAuthenticated) {
    return <Navigate to="/overview" replace />;
  }

  const handleLogin = async () => {
    setLocalError(null);
    setSubmitting(true);
    try {
      await login();
    } catch (err: unknown) {
      setLocalError(
        err instanceof Error
          ? err.message
          : "Unable to sign in to merchant account.",
      );
      setSubmitting(false);
    }
  };

  const displayError = localError ?? error;

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <h1>FashXStudio Merchant Portal</h1>
        <p>
          Manage your catalog, monitor virtual try-on activity, and configure
          your integrations.
        </p>
        {!isConfigured ? (
          <p role="alert">
            Merchant OIDC authentication is not configured for this environment.
            Set VITE_OIDC_AUTHORITY, VITE_OIDC_CLIENT_ID, and
            VITE_OIDC_REDIRECT_URI before signing in.
          </p>
        ) : null}
        {displayError ? <p role="alert">{displayError}</p> : null}
        <button
          type="button"
          onClick={() => {
            void handleLogin();
          }}
          disabled={!isConfigured || submitting}
        >
          {submitting ? "Redirecting..." : "Sign in to merchant account"}
        </button>
      </section>
    </main>
  );
}

import { createOidcUserManager } from "./oidc";

export function LoginPage() {
  const handleLogin = async () => {
    const manager = createOidcUserManager();
    await manager.signinRedirect();
  };

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <h1>FashXStudio Merchant Portal</h1>
        <p>
          Manage your catalog, monitor virtual try-on activity, and configure
          your integrations.
        </p>
        <button type="button" onClick={handleLogin}>
          Sign in to merchant account
        </button>
      </section>
    </main>
  );
}

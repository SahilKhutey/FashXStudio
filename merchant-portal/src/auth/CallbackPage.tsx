import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "./authContext";

export function CallbackPage() {
  const { completeCallback } = useAuth();
  const navigate = useNavigate();
  const handledRef = useRef(false);
  const [callbackError, setCallbackError] = useState<string | null>(null);

  useEffect(() => {
    if (handledRef.current) {
      return;
    }
    handledRef.current = true;

    completeCallback()
      .then(() => {
        navigate("/overview", { replace: true });
      })
      .catch((err: unknown) => {
        setCallbackError(
          err instanceof Error
            ? err.message
            : "Unable to complete sign-in. Please try again.",
        );
      });
  }, [completeCallback, navigate]);

  if (callbackError) {
    return (
      <main className="auth-shell">
        <section className="auth-card" role="alert">
          <h1>Sign-in failed</h1>
          <p>{callbackError}</p>
          <Link to="/login">Back to sign in</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <h1>Signing you in...</h1>
        <p>Completing your merchant authentication securely.</p>
      </section>
    </main>
  );
}

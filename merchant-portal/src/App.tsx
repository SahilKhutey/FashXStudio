import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Component, type ErrorInfo, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ApiRequestError } from "./api/client";
import { AuthProvider, useAuth } from "./auth/authContext";
import { CallbackPage } from "./auth/CallbackPage";
import { LoginPage } from "./auth/LoginPage";
import { PortalLayout } from "./components/PortalLayout";
import { CatalogPage } from "./features/catalog/CatalogPage";
import { ExportsPage } from "./features/exports/ExportsPage";
import { IntegrationsPage } from "./features/integrations/IntegrationsPage";
import { DashboardPage } from "./features/overview/DashboardPage";
import { SupportPage } from "./features/support/SupportPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        if (
          error instanceof ApiRequestError &&
          [400, 401, 403, 404, 422].includes(error.status)
        ) {
          return false;
        }
        return failureCount < 2;
      },
    },
  },
});

type ErrorBoundaryState = { hasError: boolean };

class PortalErrorBoundary extends Component<
  { children: ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Merchant portal render error:", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="portal-error-state" role="alert">
          <h1>Something went wrong</h1>
          <p>The merchant portal encountered an unexpected error. Please reload to continue.</p>
          <button type="button" onClick={() => window.location.reload()}>
            Reload portal
          </button>
        </main>
      );
    }
    return this.props.children;
  }
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return <p>Checking merchant session...</p>;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return <PortalLayout>{children}</PortalLayout>;
}

export function App() {
  return (
    <PortalErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/callback" element={<CallbackPage />} />
              <Route
                path="/overview"
                element={
                  <RequireAuth>
                    <DashboardPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/catalog"
                element={
                  <RequireAuth>
                    <CatalogPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/integrations"
                element={
                  <RequireAuth>
                    <IntegrationsPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/exports"
                element={
                  <RequireAuth>
                    <ExportsPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/support"
                element={
                  <RequireAuth>
                    <SupportPage />
                  </RequireAuth>
                }
              />
              <Route path="*" element={<Navigate to="/overview" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </QueryClientProvider>
    </PortalErrorBoundary>
  );
}

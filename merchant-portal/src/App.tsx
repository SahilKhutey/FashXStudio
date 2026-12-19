import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/authContext";
import { CallbackPage } from "./auth/CallbackPage";
import { LoginPage } from "./auth/LoginPage";
import { PortalLayout } from "./components/PortalLayout";
import { CatalogPage } from "./features/catalog/CatalogPage";
import { ExportsPage } from "./features/exports/ExportsPage";
import { IntegrationsPage } from "./features/integrations/IntegrationsPage";
import { DashboardPage } from "./features/overview/DashboardPage";
import { SupportPage } from "./features/support/SupportPage";

const queryClient = new QueryClient();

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
  );
}

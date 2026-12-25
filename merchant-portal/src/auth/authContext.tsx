import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { User } from "oidc-client-ts";
import { configureApiAuth, setActiveMerchant } from "../api/client";
import { createOidcUserManager, isOidcConfigured } from "./oidc";

type AuthContextValue = {
  isConfigured: boolean;
  isLoading: boolean;
  isAuthenticated: boolean;
  user: User | null;
  error: string | null;
  login: () => Promise<void>;
  completeCallback: () => Promise<User>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const configured = isOidcConfigured();
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(configured);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    configureApiAuth(async () => {
      if (!configured) {
        return null;
      }
      const manager = createOidcUserManager();
      const current = await manager.getUser();
      if (!current || current.expired) {
        return null;
      }
      return current.access_token;
    });

    if (!configured) {
      setIsLoading(false);
      return;
    }

    let manager;
    try {
      manager = createOidcUserManager();
    } catch (err: unknown) {
      setUser(null);
      setError(
        err instanceof Error
          ? err.message
          : "Merchant authentication configuration is invalid.",
      );
      setIsLoading(false);
      return;
    }
    let active = true;

    const handleLoaded = (loaded: User) => {
      if (active) {
        setUser(loaded);
        setError(null);
      }
    };
    const handleUnloaded = () => {
      if (active) {
        setActiveMerchant(null);
        queryClient.clear();
        setUser(null);
      }
    };
    const handleExpired = () => {
      if (active) {
        setActiveMerchant(null);
        queryClient.clear();
        setUser(null);
        setError("Your session has expired. Please sign in again.");
      }
    };

    manager.events.addUserLoaded(handleLoaded);
    manager.events.addUserUnloaded(handleUnloaded);
    manager.events.addAccessTokenExpired(handleExpired);

    manager
      .getUser()
      .then((current) => {
        if (!active) return;
        setUser(current && !current.expired ? current : null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setUser(null);
        setError(
          err instanceof Error
            ? err.message
            : "Unable to restore merchant session.",
        );
      })
      .finally(() => {
        if (active) {
          setIsLoading(false);
        }
      });

    return () => {
      active = false;
      manager.events.removeUserLoaded(handleLoaded);
      manager.events.removeUserUnloaded(handleUnloaded);
      manager.events.removeAccessTokenExpired(handleExpired);
    };
  }, [configured, queryClient]);

  const login = useCallback(async () => {
    setError(null);
    try {
      const manager = createOidcUserManager();
      await manager.signinRedirect();
    } catch (err: unknown) {
      const message =
        err instanceof Error
          ? err.message
          : "Unable to start merchant sign-in.";
      setError(message);
      throw err;
    }
  }, []);

  const completeCallback = useCallback(async () => {
    setError(null);
    const manager = createOidcUserManager();
    const signedInUser = await manager.signinRedirectCallback();
    setUser(signedInUser);
    return signedInUser;
  }, []);

  const logout = useCallback(async () => {
    setError(null);
    setActiveMerchant(null);
    queryClient.clear();
    if (!configured) {
      setUser(null);
      return;
    }
    const manager = createOidcUserManager();
    await manager.removeUser();
    setUser(null);
  }, [configured, queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      isConfigured: configured,
      isLoading,
      isAuthenticated: Boolean(user && !user.expired),
      user,
      error,
      login,
      completeCallback,
      logout,
    }),
    [configured, isLoading, user, error, login, completeCallback, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

/**
 * Environment configuration for the mobile client.
 */

export interface MobileEnv {
  apiUrl: string;
  supabaseUrl: string;
  supabaseAnonKey: string;
  devTokenLogin: boolean;
}

export interface RuntimeConfig {
  apiBaseUrl: string;
  allowDevAuth: boolean;
  supabaseUrl?: string;
  supabaseAnonKey?: string;
}

export function validateRuntimeConfig(
  config: RuntimeConfig,
  isProduction: boolean,
): RuntimeConfig {
  if (isProduction && !config.apiBaseUrl.startsWith("https://")) {
    throw new Error("Production API must use HTTPS");
  }
  if (isProduction && config.allowDevAuth) {
    throw new Error("Development authentication is disabled in production");
  }
  if (isProduction) {
    const supabaseUrl = (config.supabaseUrl ?? "").trim();
    const supabaseAnonKey = (config.supabaseAnonKey ?? "").trim();
    if (
      !supabaseUrl ||
      !supabaseUrl.startsWith("https://") ||
      supabaseUrl.includes("dummy-fashx.supabase.co")
    ) {
      throw new Error("Production Supabase URL must be configured with HTTPS");
    }
    if (!supabaseAnonKey || supabaseAnonKey === "dummy-anon-key") {
      throw new Error("Production Supabase anon key must be configured");
    }
  }
  return config;
}

const isProd =
  typeof __DEV__ !== "undefined"
    ? !__DEV__
    : process.env.NODE_ENV === "production";

const rawApiUrl = process.env.EXPO_PUBLIC_API_URL || "http://localhost:8000";
const rawSupabaseUrl =
  process.env.EXPO_PUBLIC_SUPABASE_URL ||
  (isProd ? "" : "https://dummy-fashx.supabase.co");
const rawSupabaseAnonKey =
  process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY ||
  (isProd ? "" : "dummy-anon-key");
const rawDevTokenLogin =
  (typeof __DEV__ !== "undefined" ? Boolean(__DEV__) : process.env.NODE_ENV !== "production") &&
  process.env.EXPO_PUBLIC_DEV_TOKEN_LOGIN === "1";

// Validate on module load (fail closed)
if (isProd) {
  validateRuntimeConfig(
    {
      apiBaseUrl: rawApiUrl,
      allowDevAuth: rawDevTokenLogin,
      supabaseUrl: rawSupabaseUrl,
      supabaseAnonKey: rawSupabaseAnonKey,
    },
    true,
  );
}

export const env: MobileEnv = {
  apiUrl: rawApiUrl,
  supabaseUrl: rawSupabaseUrl,
  supabaseAnonKey: rawSupabaseAnonKey,
  devTokenLogin: rawDevTokenLogin,
};

export function isDevTokenEnabled(): boolean {
  return env.devTokenLogin;
}

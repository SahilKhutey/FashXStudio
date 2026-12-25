import { api } from "../src/api/client";
import { UploadError, uploadPhoto } from "../src/lib/upload";

jest.mock("../src/lib/env", () => ({
  env: {
    apiUrl: "https://api.example.com///",
    supabaseUrl: "https://proj.supabase.co",
    supabaseAnonKey: "anon-key",
  },
}));

jest.mock("../src/lib/token", () => ({
  getAccessToken: jest.fn(async () => "tok-1"),
  getDevToken: jest.fn(() => null),
}));

jest.mock("../src/lib/supabase", () => ({
  supabase: {
    auth: {
      refreshSession: jest.fn(async () => ({ data: { session: null }, error: null })),
      signOut: jest.fn(async () => ({})),
    },
  },
}));

describe("Phase 13.15 API abort forwarding & photo upload resilience", () => {
  const originalFetch = globalThis.fetch;
  const originalXhr = globalThis.XMLHttpRequest;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    globalThis.XMLHttpRequest = originalXhr;
  });

  it("forwards caller AbortSignal to fetch signal in api()", async () => {
    const caller = new AbortController();
    let seenSignal: AbortSignal | undefined;

    globalThis.fetch = jest.fn(async (_url: string, init?: RequestInit) => {
      seenSignal = init?.signal ?? undefined;
      caller.abort();
      if (seenSignal?.aborted) {
        const abortErr = new Error("Aborted");
        abortErr.name = "AbortError";
        throw abortErr;
      }
      return new Response("{}", {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as jest.Mock;

    await expect(api("/search/products?q=kurta", { signal: caller.signal })).rejects.toMatchObject({
      status: 0,
    });
    expect(seenSignal?.aborted).toBe(true);
  });

  it("normalizes trailing slash URLs, times out cleanly, and throws UploadError on non-JSON 502", async () => {
    let openedUrl = "";
    let mode: "timeout" | "502" = "timeout";

    class FakeXHR {
      timeout = 0;
      status = 0;
      responseText = "";
      upload: { onprogress: ((e: { lengthComputable: boolean; loaded: number; total: number }) => void) | null } = {
        onprogress: null,
      };
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      ontimeout: (() => void) | null = null;
      onabort: (() => void) | null = null;

      open(_method: string, url: string) {
        openedUrl = url;
      }
      setRequestHeader() {}
      send() {
        if (mode === "timeout") {
          this.ontimeout?.();
        } else {
          this.status = 502;
          this.responseText = "<html>Bad Gateway</html>";
          this.onload?.();
        }
      }
    }

    globalThis.XMLHttpRequest = FakeXHR as unknown as typeof XMLHttpRequest;

    await expect(uploadPhoto("user 1", "file:///a.jpg", () => {})).rejects.toMatchObject({
      name: "UploadError",
      code: "upload_timeout",
    });
    expect(openedUrl).toBe("https://api.example.com/api/v1/profile/user%201/photos");

    mode = "502";
    try {
      await uploadPhoto("user-1", "file:///a.jpg", () => {});
      throw new Error("Expected UploadError");
    } catch (err) {
      expect(err).toBeInstanceOf(UploadError);
      expect(err).toBeInstanceOf(Error);
      expect((err as UploadError).status).toBe(502);
      expect((err as UploadError).message).toContain("HTTP 502");
    }
  });
});

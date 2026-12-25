import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiRequestError,
  configureApiAuth,
  request,
  resolveApiBaseUrl,
  setActiveMerchant,
} from "./client";

describe("merchant-portal API client", () => {
  afterEach(() => {
    setActiveMerchant(null);
    configureApiAuth(async () => null);
    vi.unstubAllGlobals();
  });

  it("strips trailing slashes and rejects insecure external HTTP outside dev", () => {
    expect(resolveApiBaseUrl("https://api.fashxstudio.com///", false)).toBe(
      "https://api.fashxstudio.com",
    );
    expect(resolveApiBaseUrl("http://localhost:8000/", false)).toBe(
      "http://localhost:8000",
    );
    expect(() => resolveApiBaseUrl("http://api.example.com", false)).toThrow(
      /HTTPS/,
    );
    expect(() =>
      resolveApiBaseUrl("https://user:pass@api.example.com", false),
    ).toThrow(/credentials/);
    expect(() => resolveApiBaseUrl("not-a-url", false)).toThrow(/invalid/);
  });

  it("rejects unauthenticated requests before calling fetch", async () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    await expect(request("/api/v1/test")).rejects.toMatchObject({
      status: 401,
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("sends Authorization and X-Merchant-ID headers and normalizes path slashes", async () => {
    configureApiAuth(async () => "tok-123");
    setActiveMerchant("merchant-9");
    const fetchSpy = vi.fn(
      async () =>
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
    );
    vi.stubGlobal("fetch", fetchSpy);

    const res = await request<{ ok: boolean }>("api/v1/merchant-dashboard/overview");
    expect(res.ok).toBe(true);
    const [url, init] = fetchSpy.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/merchant-dashboard\/overview$/);
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer tok-123");
    expect(headers.get("X-Merchant-ID")).toBe("merchant-9");
  });

  it("parses string detail errors safely without crashing on missing code", async () => {
    configureApiAuth(async () => "tok-123");
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(JSON.stringify({ detail: "Forbidden tenant" }), {
            status: 403,
            headers: { "Content-Type": "application/json" },
          }),
      ),
    );

    await expect(request("/api/v1/secret")).rejects.toEqual(
      expect.objectContaining({
        constructor: ApiRequestError,
        message: "Forbidden tenant",
        status: 403,
        code: undefined,
        requestId: undefined,
      }),
    );
  });
});

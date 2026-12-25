import { describe, expect, it } from "vitest";
import { assertSafeOidcUrl } from "./oidc";

describe("merchant-portal OIDC URL guard", () => {
  it("allows HTTPS URLs and localhost HTTP", () => {
    expect(
      assertSafeOidcUrl("https://auth.fashxstudio.com/realms/merchant", "OIDC authority", false),
    ).toBe("https://auth.fashxstudio.com/realms/merchant");
    expect(
      assertSafeOidcUrl("http://localhost:5173/callback", "OIDC redirect URI", false),
    ).toBe("http://localhost:5173/callback");
  });

  it("rejects non-localhost HTTP, credentials, and malformed URLs outside dev", () => {
    expect(() =>
      assertSafeOidcUrl("http://auth.example.com", "OIDC authority", false),
    ).toThrow(/HTTPS/);
    expect(() =>
      assertSafeOidcUrl("https://user:pw@auth.example.com", "OIDC authority", false),
    ).toThrow(/credentials/);
    expect(() =>
      assertSafeOidcUrl("bad-url", "OIDC authority", false),
    ).toThrow(/not a valid URL/);
  });
});

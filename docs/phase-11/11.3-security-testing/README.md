# Phase 11.3 — Security Testing

## Objective

Validate the security of FashXStudio's shopper application, merchant platform, APIs, media storage, background workers, third-party integrations, and data lifecycle.

## Scope

1. Authentication bypass (`SEC-AUTH`)
2. Broken object-level authorization (`SEC-BOLA`)
3. Cross-user image access (`SEC-IMG`)
4. Cross-tenant merchant access (`SEC-TENANT`)
5. SQL injection protections (`SEC-SQL`)
6. Input validation (`SEC-INPUT`)
7. Upload abuse (`SEC-UPLOAD`)
8. Oversized file handling (`SEC-SIZE`)
9. Malicious file content (`SEC-FILE`)
10. API rate limits (`SEC-RATE`)
11. Brute-force protection (`SEC-BRUTE`)
12. Secret exposure (`SEC-SECRET`)
13. Signed URL expiry (`SEC-URL`)
14. CORS and allowed origins (`SEC-CORS`)
15. Dependency vulnerabilities (`SEC-DEP`)
16. Log redaction (`SEC-LOG`)
17. Data deletion (`SEC-DELETE`)
18. Vendor and processor access (`SEC-VENDOR`)

## Status

LOCAL_IMPLEMENTED — local defensive security suite (`tests/security/phase_11/`), config/runner scripts (`scripts/security/`), and existing `tests/security/` suite verified; staging active rate-limit, real S3 signed-URL expiry, Cognito JWKS/revocation, destructive deletion, and vendor DPA sign-off remain `NOT RUN` / `BLOCKED`.

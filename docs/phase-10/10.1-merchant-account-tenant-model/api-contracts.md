# API Contracts — Phase 10.1

## Merchant Endpoints (`/api/v1/merchant/*`)

| Method | Path | Permission |
|---|---|---|
| `GET` | `/api/v1/merchant/me` | `merchant.read` |
| `GET` | `/api/v1/merchant/settings` | `merchant.settings.read` |
| `PATCH` | `/api/v1/merchant/settings` | `merchant.settings.update` |
| `GET` | `/api/v1/merchant/members` | `merchant.members.read` |
| `POST` | `/api/v1/merchant/members/invitations` | `merchant.members.invite` |
| `POST` | `/api/v1/merchant/members/invitations/accept` | Authenticated invitee |
| `PATCH` | `/api/v1/merchant/members/{membership_id}/role` | `merchant.members.update_role` |
| `DELETE` | `/api/v1/merchant/members/{membership_id}` | `merchant.members.revoke` |
| `GET` | `/api/v1/merchant/usage` | `usage.read` |
| `GET` | `/merchant/dashboard` | `analytics.read` |
| `GET` | `/merchant/analytics` | `analytics.read` |
| `POST` | `/merchant/products` | `catalog.product.update` |

## Platform Administration Endpoints (`/api/v1/platform/merchants/*`)

Guarded by `require_platform_admin` (`Principal.is_admin`):
`POST /`, `GET /`, `GET /{tenant_id}`, `POST /{tenant_id}/approve`, `POST /{tenant_id}/suspend`, `POST /{tenant_id}/reactivate`, `POST /{tenant_id}/close`.

## Storefront Widget Endpoints (`/widget/v1/*`, when `enable_b2b=True`)

- `POST /widget/v1/session` (hashed `X-FashX-Key` + active tenant + verified domain check -> durable `WidgetSession`)
- `POST /widget/v1/tryon` (durable session validation + `dispatch_widget_tryon` VTO seam)
- `GET /widget/v1/session/{session_token}` (durable session inspection)

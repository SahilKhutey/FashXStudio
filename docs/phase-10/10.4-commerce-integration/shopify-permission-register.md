# Shopify Permission Register

## Connector Mode
Read-only catalog synchronization.

## Approved Initial Scopes
- `read_products`
- `read_inventory`
- `read_locations`

## Prohibited Initial Scopes
- `write_products`
- `write_inventory`
- `read_orders`
- `write_orders`
- `read_customers`
- `write_customers`

## Processing Permissions
Shopify API authorization does not by itself authorize FashXStudio AI/VTO image processing; Phase 05 `CatalogAuthorizationGuard` source permissions remain mandatory.

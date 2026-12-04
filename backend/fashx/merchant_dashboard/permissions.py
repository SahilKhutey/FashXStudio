from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Depends, HTTPException, status

from .dependencies import MerchantContext, get_merchant_context

DASHBOARD_ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "OWNER": frozenset(
        {
            "dashboard:view",
            "catalog:view",
            "ingestion:view",
            "analytics:view",
            "analytics:export",
            "usage:view",
            "members:manage",
            "integrations:view",
            "integrations:manage",
            "permissions:manage",
            "support:create",
        }
    ),
    "ADMIN": frozenset(
        {
            "dashboard:view",
            "catalog:view",
            "ingestion:view",
            "analytics:view",
            "analytics:export",
            "usage:view",
            "members:manage",
            "integrations:view",
            "integrations:manage",
            "support:create",
        }
    ),
    "CATALOG_MANAGER": frozenset(
        {
            "dashboard:view",
            "catalog:view",
            "ingestion:view",
            "integrations:view",
            "support:create",
        }
    ),
    "ANALYST": frozenset(
        {
            "dashboard:view",
            "catalog:view",
            "analytics:view",
            "analytics:export",
            "usage:view",
            "support:create",
        }
    ),
    "SUPPORT": frozenset(
        {
            "dashboard:view",
            "catalog:view",
            "ingestion:view",
            "analytics:view",
            "support:create",
        }
    ),
}


def has_dashboard_permission(role: str, permission: str) -> bool:
    return permission in DASHBOARD_ROLE_PERMISSIONS.get(role.upper(), frozenset())


def require_merchant_permission(
    permission: str,
) -> Callable[[MerchantContext], Coroutine[Any, Any, MerchantContext]]:
    async def _dependency(
        context: MerchantContext = Depends(get_merchant_context),
    ) -> MerchantContext:
        if not has_dashboard_permission(context.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MERCHANT_ACCESS_DENIED",
            )
        return context

    _dependency.__name__ = f"require_dashboard_{permission.replace(':', '_')}"
    return _dependency

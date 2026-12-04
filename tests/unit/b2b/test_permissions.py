from __future__ import annotations

from uuid import uuid4

from fashx.b2b.auth.context import MerchantContext
from fashx.b2b.auth.permissions import (
    MerchantPermission,
    MerchantRoleName,
    permissions_for_role,
    role_has_permission,
)


def test_owner_has_all_merchant_permissions() -> None:
    for perm in MerchantPermission:
        assert role_has_permission(MerchantRoleName.OWNER, perm)


def test_catalog_manager_permissions_are_scoped_to_catalog() -> None:
    assert role_has_permission(MerchantRoleName.CATALOG_MANAGER, MerchantPermission.CATALOG_SYNC)
    assert role_has_permission(
        MerchantRoleName.CATALOG_MANAGER, MerchantPermission.CATALOG_PRODUCT_UPDATE
    )
    assert not role_has_permission(
        MerchantRoleName.CATALOG_MANAGER, MerchantPermission.MEMBERS_INVITE
    )
    assert not role_has_permission(
        MerchantRoleName.CATALOG_MANAGER, MerchantPermission.SETTINGS_UPDATE
    )


def test_analyst_and_viewer_boundaries() -> None:
    assert role_has_permission(MerchantRoleName.ANALYST, MerchantPermission.ANALYTICS_READ)
    assert role_has_permission(MerchantRoleName.ANALYST, MerchantPermission.USAGE_READ)
    assert not role_has_permission(MerchantRoleName.ANALYST, MerchantPermission.CATALOG_SYNC)

    assert role_has_permission(MerchantRoleName.VIEWER, MerchantPermission.MERCHANT_READ)
    assert role_has_permission(MerchantRoleName.VIEWER, MerchantPermission.CATALOG_READ)
    assert not role_has_permission(MerchantRoleName.VIEWER, MerchantPermission.SETTINGS_UPDATE)
    assert not role_has_permission(MerchantRoleName.VIEWER, MerchantPermission.ANALYTICS_READ)


def test_merchant_context_allows_checks_effective_permissions() -> None:
    ctx = MerchantContext(
        user_id=uuid4(),
        tenant_id=uuid4(),
        membership_id=uuid4(),
        role=MerchantRoleName.CATALOG_MANAGER,
        permissions=permissions_for_role(MerchantRoleName.CATALOG_MANAGER),
        tenant_status="active",
        membership_status="active",
    )
    assert ctx.allows(MerchantPermission.CATALOG_SYNC.value)
    assert not ctx.allows(MerchantPermission.MEMBERS_REVOKE.value)

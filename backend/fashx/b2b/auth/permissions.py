from __future__ import annotations

from enum import StrEnum


class MerchantPermission(StrEnum):
    MERCHANT_READ = "merchant.read"
    SETTINGS_READ = "merchant.settings.read"
    SETTINGS_UPDATE = "merchant.settings.update"
    MEMBERS_READ = "merchant.members.read"
    MEMBERS_INVITE = "merchant.members.invite"
    MEMBERS_UPDATE_ROLE = "merchant.members.update_role"
    MEMBERS_REVOKE = "merchant.members.revoke"
    CATALOG_READ = "catalog.read"
    CATALOG_SYNC = "catalog.sync"
    CATALOG_PRODUCT_UPDATE = "catalog.product.update"
    ANALYTICS_READ = "analytics.read"
    USAGE_READ = "usage.read"


class MerchantRoleName(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    CATALOG_MANAGER = "CATALOG_MANAGER"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


ROLE_RANK: dict[str, int] = {
    MerchantRoleName.VIEWER: 10,
    MerchantRoleName.ANALYST: 20,
    MerchantRoleName.CATALOG_MANAGER: 30,
    MerchantRoleName.ADMIN: 40,
    MerchantRoleName.OWNER: 50,
}


ROLE_PERMISSIONS: dict[str, frozenset[MerchantPermission]] = {
    MerchantRoleName.OWNER: frozenset(MerchantPermission),
    MerchantRoleName.ADMIN: frozenset(
        {
            MerchantPermission.MERCHANT_READ,
            MerchantPermission.SETTINGS_READ,
            MerchantPermission.SETTINGS_UPDATE,
            MerchantPermission.MEMBERS_READ,
            MerchantPermission.MEMBERS_INVITE,
            MerchantPermission.MEMBERS_UPDATE_ROLE,
            MerchantPermission.MEMBERS_REVOKE,
            MerchantPermission.CATALOG_READ,
            MerchantPermission.CATALOG_SYNC,
            MerchantPermission.CATALOG_PRODUCT_UPDATE,
            MerchantPermission.ANALYTICS_READ,
            MerchantPermission.USAGE_READ,
        }
    ),
    MerchantRoleName.CATALOG_MANAGER: frozenset(
        {
            MerchantPermission.MERCHANT_READ,
            MerchantPermission.SETTINGS_READ,
            MerchantPermission.CATALOG_READ,
            MerchantPermission.CATALOG_SYNC,
            MerchantPermission.CATALOG_PRODUCT_UPDATE,
        }
    ),
    MerchantRoleName.ANALYST: frozenset(
        {
            MerchantPermission.MERCHANT_READ,
            MerchantPermission.SETTINGS_READ,
            MerchantPermission.ANALYTICS_READ,
            MerchantPermission.USAGE_READ,
        }
    ),
    MerchantRoleName.VIEWER: frozenset(
        {
            MerchantPermission.MERCHANT_READ,
            MerchantPermission.SETTINGS_READ,
            MerchantPermission.CATALOG_READ,
        }
    ),
}


def permissions_for_role(role: str) -> frozenset[str]:
    perms = ROLE_PERMISSIONS.get(role.upper(), frozenset())
    return frozenset(p.value for p in perms)


def role_has_permission(role: str, permission: MerchantPermission | str) -> bool:
    target = permission.value if isinstance(permission, MerchantPermission) else permission
    return target in permissions_for_role(role)

from __future__ import annotations

from database.models.tenant import MerchantStatus

ALLOWED_TENANT_TRANSITIONS: dict[str, frozenset[str]] = {
    MerchantStatus.PENDING.value: frozenset(
        {MerchantStatus.ACTIVE.value, MerchantStatus.SUSPENDED.value}
    ),
    MerchantStatus.ACTIVE.value: frozenset(
        {MerchantStatus.SUSPENDED.value, MerchantStatus.CLOSED.value}
    ),
    MerchantStatus.SUSPENDED.value: frozenset(
        {MerchantStatus.ACTIVE.value, MerchantStatus.CLOSED.value}
    ),
    MerchantStatus.CLOSED.value: frozenset(),
}


def validate_tenant_transition(current_status: str, target_status: str) -> None:
    allowed = ALLOWED_TENANT_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise ValueError(
            f"INVALID_TENANT_STATE_TRANSITION: {current_status} -> {target_status}"
        )

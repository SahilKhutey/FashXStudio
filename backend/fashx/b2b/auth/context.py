from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class MerchantContext:
    user_id: UUID
    tenant_id: UUID
    membership_id: UUID
    role: str
    permissions: frozenset[str]
    tenant_status: str
    membership_status: str

    def allows(self, permission: str) -> bool:
        return permission in self.permissions

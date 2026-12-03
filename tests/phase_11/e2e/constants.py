from __future__ import annotations

VTO_SUCCESS_STATES = frozenset({"completed", "COMPLETED"})
VTO_TERMINAL_FAILURE_STATES = frozenset(
    {"failed", "cancelled", "expired", "FAILED", "CANCELLED", "EXPIRED"}
)
VTO_ACTIVE_STATES = frozenset(
    {
        "queued",
        "processing",
        "created",
        "validating",
        "retry_pending",
        "QUEUED",
        "PROCESSING",
        "CREATED",
        "VALIDATING",
        "RETRY_PENDING",
    }
)
DELETION_SUCCESS_STATE = "COMPLETED"
DISCOVERY_EXCLUDED_STATES = frozenset({"DELISTED", "TAKEDOWN", "INACTIVE", "SUSPENDED"})
REQUIRED_VTO_DISCLAIMER_PHRASE = "visual"

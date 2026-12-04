from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import quantiles


@dataclass(frozen=True)
class LatencySummary:
    sample_count: int
    p50_ms: float
    p95_ms: float
    p99_ms: float


def summarize_latencies_ms(samples_ms: list[float]) -> LatencySummary:
    """Compute P50/P95/P99 latency summary from non-empty millisecond samples."""
    if not samples_ms:
        raise ValueError("samples_ms must not be empty")
    ordered = sorted(samples_ms)
    if len(ordered) == 1:
        v = ordered[0]
        return LatencySummary(sample_count=1, p50_ms=v, p95_ms=v, p99_ms=v)
    pct = quantiles(ordered, n=100, method="inclusive")
    return LatencySummary(
        sample_count=len(ordered),
        p50_ms=round(pct[49], 2),
        p95_ms=round(pct[94], 2),
        p99_ms=round(pct[98], 2),
    )


def estimate_pilot_vto_cost(
    *,
    monthly_vto_requests: int,
    unit_cost_usd: Decimal,
    retry_overhead_ratio: Decimal = Decimal("0.05"),
) -> Decimal:
    """Compute deterministic pilot VTO provider cost estimate with retry overhead."""
    if monthly_vto_requests < 0:
        raise ValueError("monthly_vto_requests must be non-negative")
    base = Decimal(monthly_vto_requests) * unit_cost_usd
    return (base * (Decimal("1") + retry_overhead_ratio)).quantize(Decimal("0.01"))

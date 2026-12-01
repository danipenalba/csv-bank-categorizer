"""Pure layout helpers for the charts, kept apart from the painting code so they can be tested."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal


def bar_lengths(values: Sequence[Decimal], available: float) -> list[float]:
    """Scale values so the biggest bar is `available` long. Non-positive values get length 0."""
    top = max((v for v in values if v > 0), default=Decimal(0))
    if top <= 0 or available <= 0:
        return [0.0 for _ in values]
    return [float(v / top) * available if v > 0 else 0.0 for v in values]


def nice_ceiling(value: Decimal) -> Decimal:
    """Round up to 1, 2, 2.5, 5 or 10 times a power of ten (a tidy axis maximum)."""
    if value <= 0:
        return Decimal(1)
    scale = Decimal(1)
    while scale * 10 <= value:
        scale *= 10
    while scale > value:
        scale /= 10
    for step in (Decimal(1), Decimal(2), Decimal("2.5"), Decimal(5), Decimal(10)):
        if step * scale >= value:
            return step * scale
    return scale * 10  # pragma: no cover - the loop above always returns

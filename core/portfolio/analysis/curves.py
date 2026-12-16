"""Equity curves and the interleaving of trades from several members."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import accumulate

from core.portfolio.analysis.contracts import Trade


@dataclass(frozen=True)
class Curve:
    """Equity curve in money and in percent of its own capital."""

    ts: tuple[datetime, ...]
    money: tuple[float, ...]
    pct: tuple[float, ...]
    cut: datetime | None


def interleave(groups: Iterable[tuple[Trade, ...]]) -> tuple[Trade, ...]:
    """All trades of all groups, ordered by real exit time (never one group after the other)."""
    return tuple(sorted((t for g in groups for t in g), key=lambda t: t.exit_ts))


def curve(trades: tuple[Trade, ...], capital: float, cut: datetime | None) -> Curve:
    """Curve with a starting point at the first exit holding the capital itself."""
    ordered = sorted(trades, key=lambda t: t.exit_ts)
    if not ordered:
        return Curve((), (), (), cut)
    money = (capital, *(capital + s for s in accumulate(t.net for t in ordered)))
    ts = (ordered[0].exit_ts, *(t.exit_ts for t in ordered))
    pct = tuple((m - capital) / capital * 100.0 for m in money)
    return Curve(ts, money, pct, cut)

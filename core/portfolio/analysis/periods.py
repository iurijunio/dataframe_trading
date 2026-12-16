"""Cut between the history (walk-forward) and the live continuation."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from core.portfolio.analysis.contracts import Trade


def member_cut(history: tuple[Trade, ...]) -> datetime | None:
    """Cut of one member: exit of its last history trade."""
    return max((t.exit_ts for t in history), default=None)


def combined_cut(cuts: Iterable[datetime | None]) -> datetime | None:
    """Combined cut: the earliest member cut that exists."""
    return min((c for c in cuts if c is not None), default=None)


def split(trades: tuple[Trade, ...], cut: datetime | None) -> tuple[tuple[Trade, ...], tuple[Trade, ...]]:
    """Return (history, live): history enters at or before the cut, live after it."""
    if cut is None:
        return tuple(trades), ()
    history = tuple(t for t in trades if t.entry_ts <= cut)
    live = tuple(t for t in trades if t.entry_ts > cut)
    return history, live

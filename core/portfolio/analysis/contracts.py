"""Pure input contracts of the portfolio analysis (no database, no screen)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Trade:
    """One closed trade, valued per 1 contract."""

    entry_ts: datetime
    exit_ts: datetime
    net: float
    cost: float


@dataclass(frozen=True)
class MemberInput:
    """One portfolio member (a strategy on screen) with its history and live trades."""

    variant_id: int
    name: str
    timeframe: str | None
    capital: float | None  # plan capital
    has_active_plan: bool
    recorded_anyway: bool  # "gravado mesmo assim" mark
    pending: tuple  # pendencias attached to that mark
    history: tuple[Trade, ...]
    live: tuple[Trade, ...]
    live_status: str  # "ok" | "pending" | "failed"
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PortfolioInput:
    """Everything the analysis needs about one portfolio."""

    portfolio_id: int
    name: str
    capital: float | None
    currency: str
    members: tuple[MemberInput, ...]
    last_bar_ts: datetime | None
    live_sessions_by_day: tuple[date, ...]  # trading days after the earliest cut
    warnings: tuple[str, ...] = ()

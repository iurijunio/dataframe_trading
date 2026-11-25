"""Pure input contracts of the portfolio analysis (no database, no screen)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class MemberState(StrEnum):
    """Why a member can (or cannot) be analysed."""

    OK = "ok"
    NO_PLAN = "no_plan"
    NO_CAPITAL = "no_capital"
    NO_TRADES = "no_trades"


class LiveStatus(StrEnum):
    """State of a member's continuation run."""

    OK = "ok"
    PENDING = "pending"  # not run yet (history-only load)
    FAILED = "failed"


class NoticeCode(StrEnum):
    """Something the screen must tell the user; the text lives in the screen's texts module."""

    CONTINUATION_FAILED = "continuation_failed"


@dataclass(frozen=True)
class Notice:
    code: NoticeCode
    member: str | None  # member name, None for a portfolio-wide notice


@dataclass(frozen=True)
class Pending:
    """One open item of a plan recorded "mesmo assim": the gate's name and why it is open."""

    name: str
    reason: str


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
    pending: tuple[Pending, ...]  # open items attached to that mark
    history: tuple[Trade, ...]
    live: tuple[Trade, ...]
    live_status: LiveStatus
    warnings: tuple[Notice, ...] = ()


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
    warnings: tuple[Notice, ...] = ()

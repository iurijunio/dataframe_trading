"""Builds the portfolio report (members and combined) from a pure `PortfolioInput`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from core.portfolio.analysis.contracts import (
    LiveStatus,
    MemberInput,
    MemberState,
    Notice,
    Pending,
    PortfolioInput,
    Trade,
)
from core.portfolio.analysis.curves import Curve, curve, interleave
from core.portfolio.analysis.performance import (
    EMPTY,
    EMPTY_VARIATION,
    PeriodStats,
    Variation,
    period_stats,
    variation,
)
from core.portfolio.analysis.periods import combined_cut, member_cut, split


@dataclass(frozen=True)
class MemberReport:
    variant_id: int
    name: str
    timeframe: str | None
    state: MemberState
    excluded: bool
    cut: datetime | None
    live_status: LiveStatus
    history: PeriodStats
    live: PeriodStats
    variation: Variation
    curve: Curve | None
    recorded_anyway: bool
    pending: tuple[Pending, ...]


@dataclass(frozen=True)
class CombinedReport:
    cut: datetime | None
    live_sessions: int
    total: PeriodStats
    live: PeriodStats
    history: PeriodStats
    variation: Variation
    curve: Curve | None
    baseline_total: PeriodStats | None  # all-included total, only when something is excluded


@dataclass(frozen=True)
class PortfolioReport:
    portfolio_id: int
    name: str
    currency: str
    capital: float | None
    combined: CombinedReport | None  # None when the portfolio capital is not set
    members: tuple[MemberReport, ...]
    excluded: frozenset[int]
    warnings: tuple[Notice, ...]


def has_capital(capital: float | None) -> bool:
    """A capital of zero or less cannot carry a curve or a drawdown %: same as no capital."""
    return capital is not None and capital > 0


def member_state(m: MemberInput, capital: float | None) -> MemberState:
    """Why a member can (or cannot) be analysed; `capital` is the portfolio's (the plan's never counts)."""
    if not m.has_active_plan:
        return MemberState.NO_PLAN
    if not m.history:
        return MemberState.NO_TRADES
    return MemberState.OK if has_capital(capital) else MemberState.NO_CAPITAL


def build_member(m: MemberInput, excluded: bool, capital: float | None) -> MemberReport:
    """One member on the portfolio capital: its curve starts on it, % and drawdown % are over it,
    like the combined line, so every line in R$ shares one base."""
    state = member_state(m, capital)
    base = dict(
        variant_id=m.variant_id, name=m.name, timeframe=m.timeframe, state=state,
        excluded=excluded, live_status=m.live_status, recorded_anyway=m.recorded_anyway, pending=m.pending,
    )
    if state != MemberState.OK:
        return MemberReport(
            **base, cut=None, history=EMPTY, live=EMPTY, variation=EMPTY_VARIATION, curve=None
        )
    cut = member_cut(m.history)
    hist, live = period_stats(m.history, capital), period_stats(m.live, capital)
    return MemberReport(
        **base, cut=cut, history=hist, live=live, variation=variation(hist, live),
        curve=curve(m.history + m.live, capital, cut),
    )


def count_live_sessions(data: PortfolioInput, cut: datetime | None) -> int:
    if cut is None:
        return 0
    return sum(1 for d in data.live_sessions_by_day if d > cut.date())


def build_combined(data: PortfolioInput, included: tuple[MemberReport, ...], baseline: PeriodStats | None
                   ) -> CombinedReport:
    by_id = {m.variant_id: m for m in data.members}
    trades = interleave(by_id[r.variant_id].history + by_id[r.variant_id].live for r in included)
    if not trades:
        return CombinedReport(None, 0, EMPTY, EMPTY, EMPTY, EMPTY_VARIATION, None, baseline)
    cut = combined_cut(r.cut for r in included)
    hist_trades, live_trades = split(trades, cut)
    hist, live = period_stats(hist_trades, data.capital), period_stats(live_trades, data.capital)
    return CombinedReport(
        cut=cut, live_sessions=count_live_sessions(data, cut), total=period_stats(trades, data.capital),
        live=live, history=hist, variation=variation(hist, live), curve=curve(trades, data.capital, cut),
        baseline_total=baseline,
    )


def all_ok_trades(data: PortfolioInput, reports: tuple[MemberReport, ...]) -> tuple[Trade, ...]:
    by_id = {m.variant_id: m for m in data.members}
    ok = (by_id[r.variant_id] for r in reports if r.state == MemberState.OK)
    return interleave(m.history + m.live for m in ok)


def build_report(data: PortfolioInput, excluded: frozenset[int] = frozenset()) -> PortfolioReport:
    # the browser store can outlive a member (switched off, then removed): only members count
    excluded = frozenset(excluded) & {m.variant_id for m in data.members}
    members = tuple(build_member(m, m.variant_id in excluded, data.capital) for m in data.members)
    combined = None  # None when the portfolio capital is not set or not positive
    if has_capital(data.capital):
        baseline = None
        if excluded:
            baseline = period_stats(all_ok_trades(data, members), data.capital)
        included = tuple(r for r in members if r.state == MemberState.OK and not r.excluded)
        combined = build_combined(data, included, baseline)
    warnings = data.warnings + tuple(w for m in data.members for w in m.warnings)
    return PortfolioReport(
        portfolio_id=data.portfolio_id, name=data.name, currency=data.currency, capital=data.capital,
        combined=combined, members=members, excluded=excluded, warnings=warnings,
    )

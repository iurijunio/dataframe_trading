"""Builds the portfolio report (members and combined) from a pure `PortfolioInput`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from core.portfolio.analysis.contracts import MemberInput, PortfolioInput, Trade
from core.portfolio.analysis.curves import Curve, curve, interleave
from core.portfolio.analysis.performance import EMPTY, VARIATION_KEYS, PeriodStats, period_stats, variation
from core.portfolio.analysis.periods import combined_cut, member_cut, split

EMPTY_VARIATION: dict[str, float | None] = dict.fromkeys(VARIATION_KEYS)


@dataclass(frozen=True)
class MemberReport:
    variant_id: int
    name: str
    timeframe: str | None
    capital: float | None
    state: str  # "ok" | "no_plan" | "no_capital" | "no_trades"
    excluded: bool
    cut: datetime | None
    live_status: str
    history: PeriodStats
    live: PeriodStats
    variation: dict[str, float | None]
    curve: Curve | None
    recorded_anyway: bool
    pending: tuple


@dataclass(frozen=True)
class CombinedReport:
    cut: datetime | None
    live_sessions: int
    total: PeriodStats
    live: PeriodStats
    history: PeriodStats
    variation: dict[str, float | None]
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
    warnings: tuple[str, ...]


def member_state(m: MemberInput) -> str:
    """Why a member can (or cannot) be analysed."""
    if not m.has_active_plan:
        return "no_plan"
    if m.capital is None:
        return "no_capital"
    return "ok" if m.history else "no_trades"


def build_member(m: MemberInput, excluded: bool) -> MemberReport:
    state = member_state(m)
    base = dict(
        variant_id=m.variant_id, name=m.name, timeframe=m.timeframe, capital=m.capital, state=state,
        excluded=excluded, live_status=m.live_status, recorded_anyway=m.recorded_anyway, pending=m.pending,
    )
    if state != "ok":
        return MemberReport(
            **base, cut=None, history=EMPTY, live=EMPTY, variation=dict(EMPTY_VARIATION), curve=None
        )
    cut = member_cut(m.history)
    hist, live = period_stats(m.history, m.capital), period_stats(m.live, m.capital)
    return MemberReport(
        **base, cut=cut, history=hist, live=live, variation=variation(hist, live),
        curve=curve(m.history + m.live, m.capital, cut),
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
        return CombinedReport(None, 0, EMPTY, EMPTY, EMPTY, dict(EMPTY_VARIATION), None, baseline)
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
    ok = (by_id[r.variant_id] for r in reports if r.state == "ok")
    return interleave(m.history + m.live for m in ok)


def build_report(data: PortfolioInput, excluded: frozenset[int] = frozenset()) -> PortfolioReport:
    members = tuple(build_member(m, m.variant_id in excluded) for m in data.members)
    combined = None
    if data.capital is not None:
        baseline = None
        if excluded:
            baseline = period_stats(all_ok_trades(data, members), data.capital)
        included = tuple(r for r in members if r.state == "ok" and not r.excluded)
        combined = build_combined(data, included, baseline)
    warnings = data.warnings + tuple(w for m in data.members for w in m.warnings)
    return PortfolioReport(
        portfolio_id=data.portfolio_id, name=data.name, currency=data.currency, capital=data.capital,
        combined=combined, members=members, excluded=excluded, warnings=warnings,
    )

"""The single entry point the screen calls to read a portfolio from the database."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime

from core import db_manager
from core import portfolio as registry

from ..analysis.contracts import LiveStatus, MemberInput, Notice, NoticeCode, PortfolioInput, Trade
from ..analysis.periods import combined_cut, member_cut
from .cache import CACHE, CacheKey, cache_key
from .continuation import continuation_trades, session_running
from .history import history_trades
from .members import MemberSource, member_sources

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LiveResult:
    """What the continuation gave one member."""

    trades: tuple[Trade, ...]
    status: LiveStatus
    notices: tuple[Notice, ...] = ()


@dataclass(frozen=True)
class LoadClock:
    """Per-load facts every member shares: the last stored bar per symbol and today's date."""

    last_bar: dict[str, datetime]
    today: date


def load(portfolio_id: int, with_live: bool = True, today: date | None = None) -> PortfolioInput:
    """Read everything the analysis needs; `with_live` False skips the (slow) continuation.

    `today` (default `date.today()`) says whether the last bar's session can still be running.
    """
    currency = registry.moeda(portfolio_id)  # MoedaMista propagates
    info = _portfolio_row(portfolio_id)
    with db_manager.connect(read_only=True) as con:
        sources = member_sources(portfolio_id, con)
        symbols = sorted({s.symbol for s in sources if s.symbol})
        clock = LoadClock(last_bar_by_symbol(con, symbols), today or date.today())
        histories = {s.variant_id: _history(con, s) for s in sources}
        members = tuple(_member(con, s, histories[s.variant_id], clock, with_live) for s in sources)
        cut = combined_cut(member_cut(h) for h in histories.values())
        days = live_days(con, symbols, cut, clock)
    return PortfolioInput(
        portfolio_id=portfolio_id, name=info["nome"], capital=info["capital"],
        currency=currency or "", members=members,
        last_bar_ts=max(clock.last_bar.values(), default=None), live_sessions_by_day=days)


def _portfolio_row(portfolio_id: int) -> dict:
    for row in registry.listar():
        if row["portfolio_id"] == portfolio_id:
            return row
    raise KeyError(f"portfolio {portfolio_id} not found")


def _history(con, source: MemberSource) -> tuple[Trade, ...]:
    if not source.has_active_plan or source.wfa_id is None:
        return ()
    return history_trades(con, source.wfa_id)


def last_bar_by_symbol(con, symbols: list[str]) -> dict[str, datetime]:
    """Last stored bar per symbol, from the table the continuation reads (`prepare_bars`).

    Not trading_days: its row for today only comes with the next morning's reconciliation, so
    a key built from it would serve this morning's run all day.
    """
    if not symbols:
        return {}
    marks = ", ".join("?" * len(symbols))
    rows = con.execute(f"SELECT symbol, max(ts) FROM bars_m1 WHERE symbol IN ({marks}) "
                       "GROUP BY symbol", symbols).fetchall()
    return {symbol: ts for symbol, ts in rows if ts is not None}


def live_days(con, symbols: list[str], cut: datetime | None, clock: LoadClock) -> tuple[date, ...]:
    """Full trading days after the cut's date, plus today once it has bars (not in trading_days yet)."""
    if not symbols or cut is None:
        return ()
    marks = ", ".join("?" * len(symbols))
    rows = con.execute(
        f"SELECT DISTINCT date FROM trading_days WHERE symbol IN ({marks}) "
        "AND coalesce(is_partial, false) = false AND date > ? ORDER BY date",
        [*symbols, cut.date()]).fetchall()
    days = {r[0] for r in rows}
    if clock.today > cut.date() and any(ts.date() == clock.today for ts in clock.last_bar.values()):
        days.add(clock.today)
    return tuple(sorted(days))


def _member(con, source: MemberSource, history: tuple[Trade, ...],
            clock: LoadClock, with_live: bool) -> MemberInput:
    plan = source.plan
    live = LiveResult((), LiveStatus.OK)
    if with_live and plan is not None and source.symbol and history:
        live = _live(con, source, member_cut(history), clock)
    elif not with_live and plan is not None:
        live = LiveResult((), LiveStatus.PENDING)
    return MemberInput(
        variant_id=source.variant_id, name=source.name,
        timeframe=plan.timeframe if plan else None, capital=plan.capital if plan else None,
        has_active_plan=source.has_active_plan, recorded_anyway=source.recorded_anyway,
        pending=source.pending, history=history, live=live.trades, live_status=live.status,
        warnings=live.notices)


def _live(con, source: MemberSource, cut: datetime, clock: LoadClock) -> LiveResult:
    try:
        return _cached_or_run(con, source, cut, clock)
    except Exception:  # noqa: BLE001 - one broken strategy must not take the portfolio down
        log.exception("continuation failed for %s", source.name)
        return LiveResult((), LiveStatus.FAILED, (Notice(NoticeCode.CONTINUATION_FAILED, source.name),))


def _cached_or_run(con, source: MemberSource, cut: datetime, clock: LoadClock) -> LiveResult:
    key = _key(source, clock)
    cached = CACHE.get(key) if key else None
    if cached is not None:
        return LiveResult(cached, LiveStatus.OK)
    trades = continuation_trades(con, source.plan, source.symbol, cut, today=clock.today)
    if key:  # only a successful run is cached: a failure is retried on the next load
        CACHE.put(key, trades)
    return LiveResult(trades, LiveStatus.OK)


def _key(source: MemberSource, clock: LoadClock) -> CacheKey | None:
    last_bar = clock.last_bar.get(source.symbol)
    if last_bar is None:
        return None
    running = session_running(source.plan, source.symbol, last_bar, clock.today)
    return cache_key(source.plan.plano_id, last_bar, running)

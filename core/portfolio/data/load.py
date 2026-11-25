"""The single entry point the screen calls to read a portfolio from the database."""

from __future__ import annotations

import logging
from datetime import date, datetime

from core import db_manager
from core import portfolio as registry

from ..analysis.contracts import MemberInput, PortfolioInput, Trade
from ..analysis.periods import combined_cut, member_cut
from .cache import CACHE, cache_key
from .continuation import continuation_trades
from .history import history_trades
from .members import MemberSource, member_sources

log = logging.getLogger(__name__)


def load(portfolio_id: int, with_live: bool = True) -> PortfolioInput:
    """Read everything the analysis needs; `with_live` False skips the (slow) continuation."""
    sources = member_sources(portfolio_id)
    currency = registry.moeda(portfolio_id)  # MoedaMista propagates
    info = _portfolio_row(portfolio_id)
    symbols = sorted({s.symbol for s in sources if s.symbol})
    with db_manager.connect(read_only=True) as con:
        last_ts = _last_bar_by_symbol(con, symbols)
        histories = {s.variant_id: _history(con, s) for s in sources}
        members = tuple(_member(con, s, histories[s.variant_id], last_ts, with_live) for s in sources)
        cut = combined_cut(member_cut(h) for h in histories.values())
        days = _live_days(con, symbols, cut)
    return PortfolioInput(
        portfolio_id=portfolio_id, name=info["nome"], capital=info["capital"],
        currency=currency or "", members=members,
        last_bar_ts=max(last_ts.values(), default=None), live_sessions_by_day=days)


def _portfolio_row(portfolio_id: int) -> dict:
    for row in registry.listar():
        if row["portfolio_id"] == portfolio_id:
            return row
    raise KeyError(f"portfolio {portfolio_id} not found")


def _history(con, source: MemberSource) -> tuple[Trade, ...]:
    if not source.has_active_plan or source.wfa_id is None:
        return ()
    return history_trades(con, source.wfa_id)


def _last_bar_by_symbol(con, symbols: list[str]) -> dict[str, datetime]:
    if not symbols:
        return {}
    marks = ", ".join("?" * len(symbols))
    rows = con.execute(f"SELECT symbol, max(last_ts) FROM trading_days WHERE symbol IN ({marks}) "
                       "GROUP BY symbol", symbols).fetchall()
    return {symbol: ts for symbol, ts in rows if ts is not None}


def _live_days(con, symbols: list[str], cut: datetime | None) -> tuple[date, ...]:
    if not symbols or cut is None:
        return ()
    marks = ", ".join("?" * len(symbols))
    rows = con.execute(
        f"SELECT DISTINCT date FROM trading_days WHERE symbol IN ({marks}) "
        "AND coalesce(is_partial, false) = false AND date > ? ORDER BY date",
        [*symbols, cut.date()]).fetchall()
    return tuple(r[0] for r in rows)


def _member(con, source: MemberSource, history: tuple[Trade, ...],
            last_ts: dict[str, datetime], with_live: bool) -> MemberInput:
    plan = source.plan
    live, status, warnings = (), "ok", ()
    if with_live and plan is not None and source.symbol and history:
        live, status, warnings = _live(con, source, member_cut(history), last_ts.get(source.symbol))
    elif not with_live and plan is not None:
        status = "pending"
    return MemberInput(
        variant_id=source.variant_id, name=source.name,
        timeframe=((plan or {}).get("profile") or {}).get("timeframe"),
        capital=(plan or {}).get("capital"), has_active_plan=source.has_active_plan,
        recorded_anyway=source.recorded_anyway, pending=source.pending,
        history=history, live=live, live_status=status, warnings=warnings)


def _live(con, source: MemberSource, cut: datetime, last_bar: datetime | None) -> tuple:
    key = cache_key(source.plano_id, last_bar) if last_bar is not None else None
    cached = CACHE.get(key) if key else None
    if cached is not None:
        return cached, "ok", ()
    try:
        trades = continuation_trades(con, source.plan, source.symbol, cut)
    except Exception:  # noqa: BLE001 - one broken strategy must not take the portfolio down
        log.exception("continuation failed for %s", source.name)
        return (), "failed", (f"continuation_failed:{source.name}",)
    if key:
        CACHE.put(key, trades)
    return trades, "ok", ()

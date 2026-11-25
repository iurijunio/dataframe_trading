"""The single entry point the screen calls to read a portfolio from the database.

Two steps. Inside one read connection, everything is read: members, histories, the last bar
and the trading days per symbol, the cache verdict per member and, only for the symbols some
member still has to run, the bars (once per symbol). Then the connection is closed and only
then the engine runs: the capture is a separate process writing to this database during the
session, and a reader held open over the slow continuation could block it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime

from core import db_manager
from core import portfolio as registry

from ..analysis.contracts import LiveStatus, MemberInput, Notice, NoticeCode, PortfolioInput, Trade
from ..analysis.periods import combined_cut, member_cut
from .cache import CACHE, CacheKey, cache_key
from .continuation import SymbolData, continuation_trades, read_symbol, session_running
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


@dataclass(frozen=True)
class LiveJob:
    """A member whose continuation still has to run (no cached result): its cut and cache key."""

    source: MemberSource
    cut: datetime
    key: CacheKey | None


@dataclass(frozen=True)
class LiveWork:
    """The continuations as read inside the connection: settled results, runs left, their bars."""

    done: dict[int, LiveResult]  # variant id -> cache hit or failure, nothing left to run
    jobs: tuple[LiveJob, ...]
    symbols: dict[str, SymbolData]  # only the symbols some job needs; a failed read is missing


@dataclass(frozen=True)
class Snapshot:
    """Everything `load` reads from the database, so the connection can close before the engine."""

    sources: tuple[MemberSource, ...]
    histories: dict[int, tuple[Trade, ...]]
    clock: LoadClock
    days: tuple[date, ...]
    work: LiveWork


def load(portfolio_id: int, with_live: bool = True, today: date | None = None) -> PortfolioInput:
    """Read everything the analysis needs; `with_live` False skips the (slow) continuation.

    `today` (default `date.today()`) says whether the last bar's session can still be running.
    """
    currency = registry.moeda(portfolio_id)  # MoedaMista propagates
    info = _portfolio_row(portfolio_id)
    with db_manager.connect(read_only=True) as con:
        snap = read_snapshot(con, portfolio_id, with_live, today or date.today())
    live = run_live(snap.work, snap.clock)  # connection closed: see the module docstring
    members = tuple(_member(s, snap.histories[s.variant_id], live.get(s.variant_id), with_live)
                    for s in snap.sources)
    return PortfolioInput(
        portfolio_id=portfolio_id, name=info["nome"], capital=info["capital"],
        currency=currency or "", members=members,
        last_bar_ts=max(snap.clock.last_bar.values(), default=None), live_sessions_by_day=snap.days)


def read_snapshot(con, portfolio_id: int, with_live: bool, today: date) -> Snapshot:
    sources = member_sources(portfolio_id, con)
    symbols = sorted({s.symbol for s in sources if s.symbol})
    clock = LoadClock(last_bar_by_symbol(con, symbols), today)
    histories = {s.variant_id: _history(con, s) for s in sources}
    cut = combined_cut(member_cut(h) for h in histories.values())
    live = [s for s in sources if with_live and runs_live(s, histories[s.variant_id])]
    work = plan_live(con, live, histories, clock)
    return Snapshot(sources, histories, clock, live_days(con, symbols, cut, clock), work)


def runs_live(source: MemberSource, history: tuple[Trade, ...]) -> bool:
    """A continuation needs a plan, a symbol and a history to cut it from."""
    return source.plan is not None and bool(source.symbol) and bool(history)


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


def plan_live(con, sources: list[MemberSource], histories: dict, clock: LoadClock) -> LiveWork:
    """Cache verdict per member, then the bars of the symbols with a run left (none on a full hit)."""
    instruments = read_instruments({s.symbol for s in sources})
    done: dict[int, LiveResult] = {}
    jobs: list[LiveJob] = []
    for source in sources:
        try:
            verdict = _verdict(source, member_cut(histories[source.variant_id]), instruments, clock)
        except Exception:  # noqa: BLE001 - one broken strategy must not take the portfolio down
            log.exception("continuation key failed for %s", source.name)
            verdict = failed(source)
        if isinstance(verdict, LiveJob):
            jobs.append(verdict)
        else:
            done[source.variant_id] = verdict
    return LiveWork(done, tuple(jobs), read_bars(con, {j.source.symbol for j in jobs}, instruments))


def _verdict(source: MemberSource, cut: datetime, instruments: dict[str, dict],
             clock: LoadClock) -> LiveJob | LiveResult:
    if source.symbol not in instruments:  # its read failed, already logged
        return failed(source)
    key = _key(source, instruments[source.symbol], clock)
    cached = CACHE.get(key) if key else None
    if cached is not None:
        return LiveResult(cached, LiveStatus.OK)
    return LiveJob(source, cut, key)


def read_instruments(symbols: set[str]) -> dict[str, dict]:
    """Instrument YAML per symbol, read once; a symbol whose read failed is left out (and logged)."""
    found = {}
    for symbol in sorted(symbols):
        try:
            found[symbol] = db_manager.load_instrument_yaml(symbol)
        except Exception:  # noqa: BLE001 - its members are marked failed, the rest still load
            log.exception("instrument of %s could not be read", symbol)
    return found


def read_bars(con, symbols: set[str], instruments: dict[str, dict]) -> dict[str, SymbolData]:
    """Bars once per symbol; a symbol whose read failed is left out (and logged)."""
    found = {}
    for symbol in sorted(symbols):
        try:
            found[symbol] = read_symbol(con, symbol, instruments[symbol])
        except Exception:  # noqa: BLE001 - its members are marked failed, the rest still load
            log.exception("bars of %s could not be read", symbol)
    return found


def run_live(work: LiveWork, clock: LoadClock) -> dict[int, LiveResult]:
    """Every member's continuation result; runs the jobs on the bars already read (no database)."""
    results = dict(work.done)
    for job in work.jobs:
        results[job.source.variant_id] = _run(job, work.symbols.get(job.source.symbol), clock)
    return results


def _run(job: LiveJob, data: SymbolData | None, clock: LoadClock) -> LiveResult:
    if data is None:  # its bars could not be read, already logged
        return failed(job.source)
    try:
        trades = continuation_trades(data, job.source.plan, job.cut, today=clock.today)
    except Exception:  # noqa: BLE001 - one broken strategy must not take the portfolio down
        log.exception("continuation failed for %s", job.source.name)
        return failed(job.source)
    if job.key:  # only a successful run is cached: a failure is retried on the next load
        CACHE.put(job.key, trades)
    return LiveResult(trades, LiveStatus.OK)


def failed(source: MemberSource) -> LiveResult:
    return LiveResult((), LiveStatus.FAILED, (Notice(NoticeCode.CONTINUATION_FAILED, source.name),))


def _member(source: MemberSource, history: tuple[Trade, ...], live: LiveResult | None,
            with_live: bool) -> MemberInput:
    plan = source.plan
    if live is None:
        pending = not with_live and plan is not None
        live = LiveResult((), LiveStatus.PENDING if pending else LiveStatus.OK)
    return MemberInput(
        variant_id=source.variant_id, name=source.name,
        timeframe=plan.timeframe if plan else None, capital=plan.capital if plan else None,
        has_active_plan=source.has_active_plan, recorded_anyway=source.recorded_anyway,
        pending=source.pending, history=history, live=live.trades, live_status=live.status,
        warnings=live.notices)


def _key(source: MemberSource, instrument: dict, clock: LoadClock) -> CacheKey | None:
    last_bar = clock.last_bar.get(source.symbol)
    if last_bar is None:
        return None
    running = session_running(source.plan, instrument, last_bar, clock.today)
    return cache_key(source.plan.plano_id, last_bar, running)

"""The continuation of a strategy: its active plan run over the bars after the WFA cut.

Built exactly like the daily paper x backtest check (`core/papel_backtest.py`): same
profile assembly (`papel.perfil_do_plano`, never `ExecutionProfile.from_config`), same
engine over the database's full history, so the number matches what paper would have
produced. Always 1 contract, and no circuit breaker: paper's calculation applies none.
The database is read once per symbol (`read_symbol`, inside the caller's read connection);
the engine runs on that copy after the connection is closed (`continuation_trades`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np

from core import ativo, db_manager, metrics, papel
from core.engine.execution import TIMEFRAMES, prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from strategies import registry

from ..analysis.contracts import Trade
from .members import ActivePlan

# module-level so tests can swap the strategy loader for a stub
load_strategy = registry.carregar


@dataclass(frozen=True)
class SymbolData:
    """One symbol's full bar history and instrument, read once per load and shared by its members."""

    bars: dict[str, np.ndarray]  # prepare_bars format
    instrument: dict  # db_manager.load_instrument_yaml


def read_symbol(con, symbol: str, instrument: dict | None = None) -> SymbolData:
    """Everything the engine needs from the database for `symbol`; `instrument` when already read."""
    if instrument is None:
        instrument = db_manager.load_instrument_yaml(symbol)
    return SymbolData(prepare_bars(con, symbol), instrument)


def continuation_trades(data: SymbolData, plan: ActivePlan, cut: datetime,
                        today: date | None = None) -> tuple[Trade, ...]:
    """Closed trades entered after `cut`; a trade still open at the last bar is not counted.

    Runs on `data` only, never the database. `today` (default `date.today()`) says whether the
    last bar's session can still be running.
    """
    if cut.tzinfo is not None:
        raise ValueError("cut must be a naive datetime (bars are naive, on the session clock)")
    strategy_params, profile = papel.perfil_do_plano({**plan.details, "contratos": 1})
    bars, instrument = data.bars, data.instrument
    if not len(bars["ts"]):
        return ()
    session = SessionEnd.of(profile, instrument, bars["ts"][-1], today or date.today())
    res = run_strategy(bars, load_strategy(plan.strategy), strategy_params, profile, instrument,
                       vela_aberta=session.open_candle(profile.timeframe))
    if res.n_trades == 0:
        return ()
    keep = (res.trades["entry_ts"] > np.datetime64(cut, "us")) & ~still_open(res, session)
    return _kept_trades(res, keep)


@dataclass(frozen=True)
class SessionEnd:
    """Where the data ends against the session: the last bar, the closing time on the
    engine's clock (`ativo.fechamento_no_motor`, as paper does) and today's date."""

    last_bar_ts: np.datetime64
    closing: str
    today: date

    @classmethod
    def of(cls, profile, instrument: dict, last_bar_ts, today: date) -> SessionEnd:
        return cls(last_bar_ts=np.datetime64(last_bar_ts, "ns"),
                   closing=ativo.fechamento_no_motor(profile.fechamento, instrument), today=today)

    def running(self) -> bool:
        # a past day's session has ended (paper's FECHAMENTO_DIA_ENCERRADO): its last bar is a
        # real close even on a short session
        last = to_datetime(self.last_bar_ts)
        if last.date() != self.today:
            return False
        return last.hour * 60 + last.minute < ativo.hora_para_minuto(self.closing)

    def open_candle(self, timeframe: str) -> bool:
        """Whether the last bar sits in a timeframe candle the clock has not closed yet.

        Same rule as `papel.calcular`'s `vela_aberta`, live paper's flag for `run_strategy`:
        only while the session runs, and only when the last minute is not its candle's last.
        """
        step = TIMEFRAMES.get(timeframe, 1)
        if step == 1 or not self.running():
            return False
        last = to_datetime(self.last_bar_ts)
        minute = last.hour * 60 + last.minute
        return (minute // step) * step + step - 1 > minute


def session_running(plan: ActivePlan, instrument: dict, last_bar: datetime, today: date) -> bool:
    """Whether `last_bar`'s session is still running for this plan: the same test the run applies
    (`SessionEnd.running`), for callers that must know it before running (the cache key)."""
    _, profile = papel.perfil_do_plano({**plan.details, "contratos": 1})
    return SessionEnd.of(profile, instrument, last_bar, today).running()


def still_open(res, session: SessionEnd) -> np.ndarray:
    """Trades the engine closed only because the data ended, not because a real exit happened.

    Same rule as `papel.calcular`: a trade is open when it left at the last bar by a forced
    close (EXIT_CLOSE_TIME or EXIT_DATA_END) while the session is still running. The engine
    force-closes at the last bar of every day (`build_session_arrays`), so a running session's
    last stored bar shows up as EXIT_CLOSE_TIME too. Once the session has ended, that last-bar
    exit, data-end included, is the trade's real close.
    """
    if not session.running():
        return np.zeros(len(res.trades["reason"]), dtype=bool)
    t = res.trades
    at_last_bar = t["exit_ts"] == np.datetime64(session.last_bar_ts, "ns")
    forced = (t["reason"] == EXIT_CLOSE_TIME) | (t["reason"] == EXIT_DATA_END)
    return at_last_bar & forced


def _kept_trades(res, keep: np.ndarray) -> tuple[Trade, ...]:
    money = metrics.monetize(res)
    net, cost = money["liquido"], money["custo"]
    t = res.trades
    return tuple(Trade(entry_ts=to_datetime(t["entry_ts"][i]), exit_ts=to_datetime(t["exit_ts"][i]),
                       net=float(net[i]), cost=float(cost[i]))
                 for i in np.flatnonzero(keep))


def to_datetime(value) -> datetime:
    """numpy datetime64 -> naive Python datetime (microsecond precision)."""
    return np.datetime64(value, "us").item()

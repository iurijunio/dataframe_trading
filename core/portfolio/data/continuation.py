"""The continuation of a strategy: its active plan run over the bars after the WFA cut.

Built exactly like the daily paper x backtest check (`core/papel_backtest.py`): same
profile assembly (`papel.perfil_do_plano`, never `ExecutionProfile.from_config`), same
engine over the database's full history, so the number matches what paper would have
produced. Always 1 contract, and no circuit breaker: paper's calculation applies none.
Read-only: the caller passes a read connection.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np

from core import ativo, db_manager, metrics, papel
from core.engine.execution import prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from strategies import registry

from ..analysis.contracts import Trade

# module-level so tests can swap the strategy loader for a stub
load_strategy = registry.carregar


def continuation_trades(con, plan: dict, symbol: str, cut: datetime,
                        today: date | None = None) -> tuple[Trade, ...]:
    """Closed trades entered after `cut`; a trade still open at the last bar is not counted.

    `today` (default `date.today()`) says whether the last bar's session can still be running.
    """
    if cut.tzinfo is not None:
        raise ValueError("cut must be a naive datetime (bars are naive, on the session clock)")
    strategy_params, profile = papel.perfil_do_plano({**plan, "contratos": 1})
    bars = prepare_bars(con, symbol)
    if not len(bars["ts"]):
        return ()
    instrument = db_manager.load_instrument_yaml(symbol)
    res = run_strategy(bars, load_strategy(plan["strategy"]), strategy_params, profile, instrument)
    if res.n_trades == 0:
        return ()
    session = SessionEnd(last_bar_ts=bars["ts"][-1],
                         closing=ativo.fechamento_no_motor(profile.fechamento, instrument),
                         today=today or date.today())
    keep = (res.trades["entry_ts"] > np.datetime64(cut, "us")) & ~still_open(res, session)
    return _kept_trades(res, keep)


@dataclass(frozen=True)
class SessionEnd:
    """Where the data ends against the session: the last bar, the closing time on the
    engine's clock (`ativo.fechamento_no_motor`, as paper does) and today's date."""

    last_bar_ts: np.datetime64
    closing: str
    today: date

    def running(self) -> bool:
        # a past day's session has ended (paper's FECHAMENTO_DIA_ENCERRADO): its last bar is a
        # real close even on a short session
        last = to_datetime(self.last_bar_ts)
        if last.date() != self.today:
            return False
        return last.hour * 60 + last.minute < ativo.hora_para_minuto(self.closing)


def still_open(res, session: SessionEnd) -> np.ndarray:
    """Trades the engine closed only because the data ended, not because a real exit happened.

    The engine force-closes at the last bar of every day (`build_session_arrays`), so with
    today's session still running the last stored bar closes an open position with
    EXIT_CLOSE_TIME, not EXIT_DATA_END. Such a close is not a real exit: the trade is still
    open and must not be counted yet.
    """
    t = res.trades
    at_last_bar = t["exit_ts"] == np.datetime64(session.last_bar_ts, "ns")
    forced = (t["reason"] == EXIT_CLOSE_TIME) | (t["reason"] == EXIT_DATA_END)
    return (t["reason"] == EXIT_DATA_END) | (at_last_bar & forced & session.running())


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

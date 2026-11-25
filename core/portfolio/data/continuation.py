"""The continuation of a strategy: its active plan run over the bars after the WFA cut.

Built exactly like the daily paper x backtest check (`core/papel_backtest.py`): same
profile assembly (`papel.perfil_do_plano`, never `ExecutionProfile.from_config`), same
engine over the database's full history, so the number matches what paper would have
produced. Always 1 contract, and no circuit breaker: paper's calculation applies none.
Read-only: the caller passes a read connection.
"""

from __future__ import annotations

from datetime import datetime

import numpy as np

from core import db_manager
from core import metrics, papel
from core.engine.execution import prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from strategies import registry

from ..analysis.contracts import Trade

# module-level so tests can swap the strategy loader for a stub
load_strategy = registry.carregar


def continuation_trades(con, plan: dict, symbol: str, cut: datetime) -> tuple[Trade, ...]:
    """Closed trades entered after `cut`; a trade still open at the last bar is not counted."""
    strategy_params, profile = papel.perfil_do_plano({**plan, "contratos": 1})
    bars = prepare_bars(con, symbol)
    if not len(bars["ts"]):
        return ()
    module = load_strategy(plan["strategy"])
    res = run_strategy(bars, module, strategy_params, profile, db_manager.load_instrument_yaml(symbol))
    if res.n_trades == 0:
        return ()
    keep = (res.trades["entry_ts"] > np.datetime64(cut, "us")) & ~still_open(res, bars["ts"][-1], profile)
    return _kept_trades(res, keep)


def still_open(res, last_bar_ts, profile) -> np.ndarray:
    """Trades the engine closed only because the data ended, not because a real exit happened.

    The engine force-closes at the last bar of every day (`build_session_arrays`), so with
    today's session still running the last stored bar closes an open position with
    EXIT_CLOSE_TIME, not EXIT_DATA_END. Such a close before the profile's closing time is not
    a real exit: the trade is still open and must not be counted yet.
    """
    t = res.trades
    at_last_bar = t["exit_ts"] == np.datetime64(last_bar_ts, "ns")
    forced = (t["reason"] == EXIT_CLOSE_TIME) | (t["reason"] == EXIT_DATA_END)
    session_running = _minute_of_day(last_bar_ts) < _minute_of_day(profile.fechamento)
    return (t["reason"] == EXIT_DATA_END) | (at_last_bar & forced & session_running)


def _minute_of_day(value) -> int:
    """Minute of the day of a "HH:MM" string or a numpy datetime64."""
    if isinstance(value, str):
        hours, minutes = value.split(":")
        return int(hours) * 60 + int(minutes)
    moment = to_datetime(value)
    return moment.hour * 60 + moment.minute


def _kept_trades(res, keep: np.ndarray) -> tuple[Trade, ...]:
    money = metrics.monetize(res)
    n = res.n_trades
    net = np.broadcast_to(money["liquido"], n)
    cost = np.broadcast_to(money["custo"], n)
    t = res.trades
    return tuple(Trade(entry_ts=to_datetime(t["entry_ts"][i]), exit_ts=to_datetime(t["exit_ts"][i]),
                       net=float(net[i]), cost=float(cost[i]))
                 for i in np.flatnonzero(keep))


def to_datetime(value) -> datetime:
    """numpy datetime64 -> naive Python datetime (microsecond precision)."""
    return np.datetime64(value, "us").item()

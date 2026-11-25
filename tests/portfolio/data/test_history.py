from __future__ import annotations

from datetime import datetime

from core import db_manager as db
from core.portfolio.data.history import history_trades
from core.engine.execution import prepare_bars
from tests.portfolio import factory

T = datetime


def _read(wfa_id):
    with db.connect(read_only=True) as con:
        return history_trades(con, wfa_id)


def test_history_divides_by_contracts(banco):
    factory.seed_trades(1, [(T(2026, 1, 5, 10), T(2026, 1, 5, 11), 300.0, 3)])
    (trade,) = _read(1)
    assert trade.net == 100.0
    assert trade.cost == 0.0


def test_history_ordered_by_exit(banco):
    factory.seed_trades(1, [
        (T(2026, 1, 5, 10), T(2026, 1, 6, 11), 10.0, 1),
        (T(2026, 1, 5, 10), T(2026, 1, 5, 11), 20.0, 1),
    ])
    assert [t.net for t in _read(1)] == [20.0, 10.0]


def test_seed_bars_readable_by_prepare_bars(banco):
    factory.seed_bars("WIN$N", T(2026, 1, 5), 2)
    with db.connect(read_only=True) as con:
        bars = prepare_bars(con, "WIN$N")
        days = con.execute("SELECT count(*) FROM trading_days").fetchone()[0]
    assert len(bars["close"]) == 2 * 8 * 60
    assert days == 2

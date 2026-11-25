from __future__ import annotations

from datetime import datetime

from core import db_manager
from core.engine.execution import prepare_bars
from tests.portfolio import factory


def test_seed_bars_readable_by_prepare_bars(banco):
    factory.seed_bars("WIN$N", datetime(2026, 1, 5), 2)
    with db_manager.connect(read_only=True) as con:
        bars = prepare_bars(con, "WIN$N")
        days = con.execute("SELECT count(*) FROM trading_days").fetchone()[0]
    assert len(bars["close"]) == 2 * 8 * 60
    assert days == 2

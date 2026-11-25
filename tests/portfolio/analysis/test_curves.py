from datetime import datetime, timedelta

from core.portfolio.analysis.contracts import Trade
from core.portfolio.analysis.curves import curve, interleave

T0 = datetime(2024, 1, 2, 10, 0)


def trade(hours, net):
    start = T0 + timedelta(hours=hours)
    return Trade(entry_ts=start, exit_ts=start + timedelta(hours=1), net=net, cost=0.0)


def test_curve_pct_starts_at_zero_and_uses_own_capital():
    result = curve((trade(0, 100.0), trade(2, -50.0)), 1000.0, None)
    assert result.money[0] == 1000.0
    assert result.pct[0] == 0.0
    assert result.money[-1] == 1050.0
    assert result.pct[-1] == 5.0
    assert result.ts[0] == T0 + timedelta(hours=1)
    assert result.ts[0] == result.ts[1]
    assert len(result.money) == 3  # n trades give n + 1 points
    assert len(result.ts) == len(result.money) == len(result.pct)


def test_curve_keeps_cut():
    cut = T0 + timedelta(days=1)
    assert curve((trade(0, 1.0),), 100.0, cut).cut == cut


def test_interleave_orders_by_exit_across_members():
    a = (trade(0, 1.0), trade(4, 1.0))
    b = (trade(2, 2.0), trade(6, 2.0))
    merged = interleave([a, b])
    assert [t.exit_ts for t in merged] == sorted(t.exit_ts for t in merged)
    assert [t.net for t in merged] == [1.0, 2.0, 1.0, 2.0]

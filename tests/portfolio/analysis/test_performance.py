from dataclasses import fields
from datetime import datetime, timedelta

import pytest

from core import metrics
from core.portfolio.analysis.contracts import Trade
from core.portfolio.analysis.performance import (
    EMPTY,
    EMPTY_VARIATION,
    VARIATION_KEYS,
    PeriodStats,
    Variation,
    period_stats,
    variation,
)

T0 = datetime(2024, 1, 2, 10, 0)
NETS = [100.0, -50.0, 30.0, -20.0, 80.0]


def make_trades():
    return tuple(
        Trade(T0 + timedelta(days=i), T0 + timedelta(days=i, hours=1), n, 2.0) for i, n in enumerate(NETS)
    )


def test_period_stats_matches_metrics_resumo():
    trades = make_trades()
    ref = metrics.resumo(NETS, [2.0] * 5, [t.exit_ts for t in trades], 10000.0)
    got = period_stats(trades, 10000.0)
    assert got.trades == ref["trades"]
    assert got.net_profit == ref["lucro_liquido"]
    assert got.max_drawdown == ref["max_drawdown"]
    assert got.max_drawdown_pct_capital == ref["max_drawdown_pct_capital"]
    assert got.profit_factor == ref["profit_factor"]
    assert got.win_rate == ref["win_rate"]
    assert got.sharpe == ref["sharpe"]
    assert got.profit_per_trade == ref["expectativa"]


def test_period_stats_sorts_by_exit():
    trades = make_trades()
    assert period_stats(tuple(reversed(trades)), 10000.0) == period_stats(trades, 10000.0)


def test_empty_period_is_EMPTY():
    assert period_stats((), 10000.0) == EMPTY
    assert EMPTY.trades == 0 and EMPTY.net_profit is None


def test_variation_only_for_ratio_keys():
    stats = period_stats(make_trades(), 10000.0)
    out = variation(stats, stats)
    assert isinstance(out, Variation)
    assert tuple(f.name for f in fields(Variation)) == VARIATION_KEYS


def test_variation_value():
    hist = PeriodStats(5, 1.0, 1.0, 1.0, 2.0, 0.5, 1.0, 10.0)
    live = PeriodStats(5, 1.0, 1.0, 1.0, 3.0, 0.25, 1.0, -5.0)
    out = variation(hist, live)
    assert out.profit_per_trade == pytest.approx(-150.0)
    assert out.profit_factor == pytest.approx(50.0)
    assert out.win_rate == pytest.approx(-50.0)
    assert out.sharpe == pytest.approx(0.0)


def test_variation_none_when_history_zero_or_inf():
    live = PeriodStats(5, 1.0, 1.0, 1.0, 2.0, 0.5, 1.0, 10.0)
    hist = PeriodStats(5, 1.0, 1.0, 1.0, float("inf"), 0.0, -float("inf"), 10.0)
    out = variation(hist, live)
    assert out.profit_factor is None
    assert out.win_rate is None
    assert out.sharpe is None
    assert out.profit_per_trade == pytest.approx(0.0)


def test_variation_none_when_live_is_inf():
    hist = PeriodStats(5, 1.0, 1.0, 1.0, 1.5, 0.5, 1.0, 10.0)
    live = PeriodStats(5, 1.0, 1.0, 1.0, float("inf"), float("nan"), 1.0, 10.0)
    out = variation(hist, live)
    assert out.profit_factor is None
    assert out.win_rate is None


def test_no_live_trades_gives_empty_live_and_no_variation():
    hist = period_stats(make_trades(), 10000.0)
    live = period_stats((), 10000.0)
    assert live == EMPTY
    assert variation(hist, live) == EMPTY_VARIATION


def test_variation_against_a_negative_history_is_an_improvement():
    # -100 -> -50 per trade is better: the change is over |history|, so it reads +50 %, not -50 %
    hist = PeriodStats(5, 1.0, 1.0, 1.0, 1.0, 0.5, 1.0, -100.0)
    live = PeriodStats(5, 1.0, 1.0, 1.0, 1.0, 0.5, 1.0, -50.0)
    assert variation(hist, live).profit_per_trade == pytest.approx(50.0)

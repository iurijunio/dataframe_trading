"""Per-period performance (history x live) and the history-vs-live variation rule."""

from __future__ import annotations

import math
from dataclasses import dataclass

from core import metrics
from core.portfolio.analysis.contracts import Trade

VARIATION_KEYS = ("profit_per_trade", "profit_factor", "win_rate", "sharpe")


@dataclass(frozen=True)
class PeriodStats:
    """Metrics of one period; every metric is None when the period has no trades."""

    trades: int
    net_profit: float | None
    max_drawdown: float | None
    max_drawdown_pct_capital: float | None
    profit_factor: float | None  # may be +inf with no losing trade
    win_rate: float | None
    sharpe: float | None
    profit_per_trade: float | None


EMPTY = PeriodStats(0, None, None, None, None, None, None, None)


def period_stats(trades: tuple[Trade, ...], capital: float) -> PeriodStats:
    """Stats of `trades` through the shared `metrics.resumo` ruler.

    Live periods use the same base capital as history, so drawdown % is
    comparable between the two.
    """
    if not trades:
        return EMPTY
    ordered = sorted(trades, key=lambda t: t.exit_ts)
    res = metrics.resumo(
        [t.net for t in ordered], [t.cost for t in ordered], [t.exit_ts for t in ordered], capital
    )
    return PeriodStats(
        trades=res["trades"],
        net_profit=res["lucro_liquido"],
        max_drawdown=res["max_drawdown"],
        max_drawdown_pct_capital=res["max_drawdown_pct_capital"],
        profit_factor=res["profit_factor"],
        win_rate=res["win_rate"],
        sharpe=res["sharpe"],
        profit_per_trade=res["expectativa"],
    )


def _change_pct(hist: float | None, live: float | None) -> float | None:
    if hist is None or live is None or hist == 0:
        return None
    if not (math.isfinite(hist) and math.isfinite(live)):
        return None
    return (live - hist) / abs(hist) * 100.0


@dataclass(frozen=True)
class Variation:
    """Percent change live vs history; None where it is not meaningful."""

    profit_per_trade: float | None
    profit_factor: float | None
    win_rate: float | None
    sharpe: float | None


EMPTY_VARIATION = Variation(None, None, None, None)


def variation(history: PeriodStats, live: PeriodStats) -> Variation:
    """Percent change live vs history, only for the ratio metrics."""
    return Variation(**{k: _change_pct(getattr(history, k), getattr(live, k)) for k in VARIATION_KEYS})

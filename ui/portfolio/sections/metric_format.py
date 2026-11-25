"""How a metric value and its variation look on the Portfolio v2 screen (mockup 3c rules)."""

from __future__ import annotations

import math
from datetime import datetime

from dash import html

from core.portfolio.analysis.performance import PeriodStats
from ui.components.cartao import dinheiro, inteiro, num, pct
from ui.portfolio import texts
from ui.portfolio.icons import icon

MISSING = "—"  # em dash: no value (an infinite profit factor has its own sign)
HIDDEN_BELOW = 0.5  # a variation under half a percent is noise: not shown
SHOWN_CAP = 999.0

# Which way is better for each metric: +1 higher, -1 lower, 0 neither (trades)
DIRECTION = {
    "net_profit": 1, "max_drawdown": -1, "profit_factor": 1, "sharpe": 1, "win_rate": 1,
    "trades": 0, "profit_per_trade": 1,
}


def finite(v: float | None) -> bool:
    return v is not None and math.isfinite(v)


def money(v: float | None, currency: str, signed: bool = False) -> str:
    if not finite(v):
        return MISSING
    plus = "+" if signed and v > 0 else ""
    return plus + dinheiro(v, currency)


def metric_text(key: str, stats: PeriodStats, currency: str) -> str:
    """The value of `key` read from `stats`, formatted for the KPI strip or a card."""
    if key == "trades":
        return inteiro(stats.trades) if stats.trades else MISSING
    v = getattr(stats, key)
    if key == "net_profit" or key == "profit_per_trade":
        return money(v, currency, signed=True)
    if key == "max_drawdown":
        return money(-v if finite(v) else None, currency)
    if v == math.inf and key == "profit_factor":
        return texts.INFINITE  # no losing trade yet: not the same as no data
    if not finite(v):
        return MISSING
    return pct(v) if key == "win_rate" else num(v)


def infinite(key: str, stats: PeriodStats) -> bool:
    return key == "profit_factor" and stats.profit_factor == math.inf


def metric_value(key: str, stats: PeriodStats) -> float | None:
    return float(stats.trades) if key == "trades" else getattr(stats, key)


def change_pct(before: float | None, after: float | None) -> float | None:
    """Percent change from `before` to `after`; None where it means nothing."""
    if not (finite(before) and finite(after)) or before == 0:
        return None
    return (after - before) / abs(before) * 100.0


def delta_class(change: float, direction: int) -> str:
    if direction == 0:
        return "pv2-delta"
    return "pv2-delta pos" if change * direction > 0 else "pv2-delta neg"


def delta_chip(change: float | None, direction: int, arrow: bool) -> html.Span | None:
    """The small variation chip; None when there is no meaningful change to show.

    With `arrow` (history x live of the ratio metrics) the sign is the arrow; without it
    (the KPI totals) the sign is written in the number.
    """
    if change is None or abs(change) < HIDDEN_BELOW:
        return None
    size = "999+" if abs(change) > SHOWN_CAP else f"{abs(change):.0f}"
    sign = "+" if change > 0 else "-"
    if not arrow:
        return html.Span(f"{sign}{size}%", className=delta_class(change, direction))
    parts = [icon("up" if change > 0 else "down", 9), html.Span(sign, className="pv2-sr"), f"{size}%"]
    return html.Span(parts, className=delta_class(change, direction))


def day(ts: datetime | None) -> str:
    return ts.strftime("%d/%m/%Y") if ts else MISSING

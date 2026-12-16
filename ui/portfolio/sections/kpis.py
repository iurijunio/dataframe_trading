"""The KPI strip of Portfolio v2: six numbers of the combined portfolio and their live part.

`render(report)` returns the children of the `ids.KPIS` section. While a strategy is
switched off, each KPI also shows how the total moved from the all-included baseline
(signed number, no arrow: arrows are for the history x live ratios of the cards).
"""

from __future__ import annotations

from dash import html

from core.portfolio.analysis.performance import PeriodStats
from core.portfolio.analysis.report import CombinedReport, PortfolioReport
from ui.components.cartao import dica
from ui.portfolio import texts
from ui.portfolio.figures import empty_message
from ui.portfolio.sections.metric_format import (
    DIRECTION,
    MISSING,
    change_pct,
    delta_chip,
    metric_text,
    metric_value,
)


def baseline_chip(key: str, combined: CombinedReport) -> html.Span | None:
    baseline = combined.baseline_total
    if baseline is None:
        return None
    change = change_pct(metric_value(key, baseline), metric_value(key, combined.total))
    return delta_chip(change, DIRECTION[key], arrow=False)


def value_class(key: str, total: PeriodStats) -> str:
    if key != "net_profit" or total.net_profit is None:
        return "pv2-kpi-v pv2-n"
    return "pv2-kpi-v pv2-n " + ("pos" if total.net_profit >= 0 else "neg")


def kpi(key: str, combined: CombinedReport, currency: str, simulated: bool) -> html.Div:
    chip = baseline_chip(key, combined) if simulated else None
    label = html.Div([texts.KPI_LABELS[key], dica(texts.KPI_TIPS[key]), chip], className="pv2-kpi-l")
    live = metric_text(key, combined.live, currency) if combined.live.trades else MISSING
    dot = html.Span(className="pv2-dot")
    line = html.Div([dot, texts.KPI_LIVE + " ", html.Span(live, className="pv2-n")], className="pv2-kpi-s")
    value = html.Div(metric_text(key, combined.total, currency), className=value_class(key, combined.total))
    return html.Div([label, value, line], className="pv2-kpi")


def render(report: PortfolioReport | None) -> list:
    if report is None:
        return []
    combined = report.combined
    if combined is None:
        return [html.Div(texts.NO_CAPITAL, className="pv2-kpis-empty")]
    if not combined.total.trades:
        return [html.Div(empty_message(report) or texts.NONE_INCLUDED, className="pv2-kpis-empty")]
    simulated = bool(report.excluded)
    return [kpi(key, combined, report.currency, simulated) for key in texts.KPI_LABELS]

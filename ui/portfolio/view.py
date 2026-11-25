"""What the screen draws for one portfolio: cards, KPI strip, legend and chart, from the cached input.

`render(portfolio_id, state)` runs only the analysis (`report_cache.report_for`): switching a
strategy off, hiding a line or changing the mode never reads the database.
"""

from __future__ import annotations

from dataclasses import dataclass

from core.portfolio.analysis.report import PortfolioReport
from ui.portfolio import chart_range, figures, report_cache, texts
from ui.portfolio.sections import cards, kpis, legend


@dataclass(frozen=True)
class ViewState:
    """The browser stores that shape the drawing (raw values as Dash hands them over)."""

    excluded: dict | None = None  # {str(portfolio_id): [variant ids]}
    hidden: dict | None = None  # {str(portfolio_id): [legend line keys]}
    highlighted: int | str | None = None  # variant id of the picked card
    mode: str | None = "pct"
    pick: dict | None = None  # chart_range pick {"key", "rev"}


def excluded_of(excluded: dict | None, portfolio_id: int) -> frozenset[int]:
    return frozenset(int(v) for v in (excluded or {}).get(str(portfolio_id), []))


def hidden_of(hidden: dict | None, portfolio_id: int) -> frozenset[str]:
    return frozenset(str(k) for k in (hidden or {}).get(str(portfolio_id), []))


def highlighted_of(report: PortfolioReport, picked: int | str | None) -> int | None:
    """The picked card, only when it is a member of this portfolio (a pick can outlive a switch)."""
    members = {m.variant_id for m in report.members}
    return picked if isinstance(picked, int) and picked in members else None


def figure(report: PortfolioReport, state: ViewState, highlighted: int | None):
    mode = state.mode if state.mode in figures.MODES else "pct"
    fig = figures.equity_figure(report, mode, hidden_of(state.hidden, report.portfolio_id), highlighted)
    chart_range.apply(fig, report, state.pick)
    return fig


def render(portfolio_id: int | None, state: ViewState) -> tuple:
    """(cards, kpis, legend, figure) of the portfolio; empty sections without one."""
    if portfolio_id is None:
        return [], kpis.render(None), [], figures.empty_figure(texts.CHART_EMPTY_NO_MEMBERS)
    report = report_cache.report_for(portfolio_id, excluded_of(state.excluded, portfolio_id))
    highlighted = highlighted_of(report, state.highlighted)
    return (cards.render(report, highlighted), kpis.render(report),
            legend.render(report, hidden_of(state.hidden, portfolio_id)), figure(report, state, highlighted))

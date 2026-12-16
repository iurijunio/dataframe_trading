"""Server redraws after an exclusion, a mode or a period change: no card or chip is re-created.

Re-creating a component whose pattern id a callback uses, or redrawing the children of a card,
costs about a second in this app. So only a load (`select.py`) draws the cards; an exclusion
flips the cards' and chips' classes in the browser (`browser.py`) and the server redraws only
what holds new numbers:

- `redraw_summary`: the KPI strip, the combined card slot (no pattern ids inside) and whether
  the restore bar shows (the report knows every excluded member, the page only the cards).
- `redraw_figure`: the server figure in `ids.STORE_FIGURE` (exclusion, mode or period).

Both run `build_report` on the cached input (`report_cache.report_for`, which keeps the report,
so the two share one build): no database read.
"""

from __future__ import annotations

import logging

from dash import Input, Output, State
from dash.exceptions import PreventUpdate

from core.portfolio.analysis.report import PortfolioReport
from ui.portfolio import ids, report_cache, texts
from ui.portfolio.callbacks.select import open_id
from ui.portfolio.figures import empty_figure
from ui.portfolio.sections import cards, kpis
from ui.portfolio.sections.spark import span_of
from ui.portfolio.view import excluded_of, figure, highlighted_of

log = logging.getLogger(__name__)


def report_of(open_data, excluded) -> PortfolioReport:
    portfolio_id = open_id(open_data)
    if portfolio_id is None or report_cache.CACHE.get(portfolio_id) is None:
        raise PreventUpdate  # no cached input: a reload is under way and repaints everything
    try:
        return report_cache.report_for(portfolio_id, excluded_of(excluded, portfolio_id))
    except Exception:
        log.exception("could not redraw portfolio %s", portfolio_id)
        raise PreventUpdate from None


def redraw_summary(excluded, open_data, highlighted) -> tuple:
    report = report_of(open_data, excluded)
    combined = cards.combined_block(report, span_of(report), highlighted_of(report, highlighted))
    return kpis.render(report), combined, cards.restore_classes(bool(report.excluded))


def redraw_figure(excluded, mode, pick, open_data) -> dict:
    report = report_of(open_data, excluded)
    try:
        return figure(report, mode, pick)
    except Exception:
        log.exception("could not draw the chart of portfolio %s", report.portfolio_id)
        return empty_figure(texts.DRAW_FAILED, report.portfolio_id).to_dict()


def register(app) -> None:
    excluded, opened = Input(ids.STORE_EXCLUDED, "data"), State(ids.STORE_OPEN, "data")
    app.callback(Output(ids.KPIS, "children", allow_duplicate=True), Output(ids.COMBINED_SLOT, "children"),
                 Output(ids.RESTORE_BAR, "className"), excluded, opened, State(ids.STORE_HIGHLIGHT, "data"),
                 prevent_initial_call=True)(redraw_summary)
    app.callback(Output(ids.STORE_FIGURE, "data", allow_duplicate=True),
                 excluded, Input(ids.MODE, "value"), Input(ids.STORE_RANGE, "data"), opened,
                 prevent_initial_call=True)(redraw_figure)

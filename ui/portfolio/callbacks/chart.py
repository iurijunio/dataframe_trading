"""Chart controls: period pills and zoom reset, the zoom label, legend eyes and the picked card.

Each writes one store that `select.render_update` listens to. Pills: `ids.RANGE` is a RadioItems,
and clicking the pill already chosen fires nothing, so after applying a period it goes back to
None. Legend chips and card buttons are re-created on each redraw (n_clicks 0): only a real
click counts.
"""

from __future__ import annotations

import logging

from dash import ALL, Input, Output, State, ctx, no_update
from dash.exceptions import PreventUpdate

from ui.portfolio import chart_range, ids, report_cache
from ui.portfolio.callbacks.select import open_id
from ui.portfolio.callbacks.trigger import clicked
from ui.portfolio.figures import COMBINED_KEY
from ui.portfolio.view import excluded_of

log = logging.getLogger(__name__)


def pick_range(key, _reset, previous) -> tuple:
    if ctx.triggered_id == ids.ZOOM_RESET:
        if not clicked(ctx):
            raise PreventUpdate
        return chart_range.next_pick(chart_range.ALL, previous), no_update
    if key is None:
        raise PreventUpdate
    return chart_range.next_pick(key, previous), None


def zoom_label(relayout, pick, open_data, excluded) -> str:
    if ctx.triggered_id == ids.CHART:
        text = chart_range.relayout_text(relayout)
        if text is None:
            raise PreventUpdate
        return text
    portfolio_id = open_id(open_data)
    if portfolio_id is None or not pick:
        return chart_range.window_text(None)
    try:
        report = report_cache.report_for(portfolio_id, excluded_of(excluded, portfolio_id))
    except Exception:
        log.exception("zoom label: could not read portfolio %s", portfolio_id)
        raise PreventUpdate from None
    return chart_range.window_text(chart_range.window(report, pick.get("key")))


def toggle_line(_clicks, hidden, open_data) -> dict:
    """Hidden lines are kept per portfolio ({str(portfolio_id): [line keys]}), like the exclusions."""
    portfolio_id = open_id(open_data)
    if portfolio_id is None or not clicked(ctx):
        raise PreventUpdate
    key = str(portfolio_id)
    current = set((hidden or {}).get(key, []))
    return {**(hidden or {}), key: sorted(current ^ {ctx.triggered_id["index"]})}


def pick_card(_clicks, highlighted):
    """Pick a strategy (its line stands out); the combined card, or the picked one again, clears it."""
    if not clicked(ctx):
        raise PreventUpdate
    index = ctx.triggered_id["index"]
    if index == COMBINED_KEY or index == highlighted:
        return None
    return index


def register(app) -> None:
    app.callback(Output(ids.STORE_RANGE, "data"), Output(ids.RANGE, "value"),
                 Input(ids.RANGE, "value"), Input(ids.ZOOM_RESET, "n_clicks"),
                 State(ids.STORE_RANGE, "data"), prevent_initial_call=True)(pick_range)
    app.callback(Output(ids.ZOOM_LABEL, "children"),
                 Input(ids.CHART, "relayoutData"), Input(ids.STORE_RANGE, "data"),
                 State(ids.STORE_OPEN, "data"), State(ids.STORE_EXCLUDED, "data"),
                 prevent_initial_call=True)(zoom_label)
    app.callback(Output(ids.STORE_HIDDEN, "data"),
                 Input({"type": ids.LEGEND_CHIP_TYPE, "index": ALL}, "n_clicks"),
                 State(ids.STORE_HIDDEN, "data"), State(ids.STORE_OPEN, "data"),
                 prevent_initial_call=True)(toggle_line)
    app.callback(Output(ids.STORE_HIGHLIGHT, "data"),
                 Input({"type": ids.CARD_TYPE, "index": ALL}, "n_clicks"),
                 State(ids.STORE_HIGHLIGHT, "data"), prevent_initial_call=True)(pick_card)

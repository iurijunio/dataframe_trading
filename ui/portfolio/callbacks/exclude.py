"""Switching a strategy off (or on) in this analysis only; "Restaurar tudo" switches every one back on.

The choice lives in the browser store `STORE_EXCLUDED` ({str(portfolio_id): [variant ids]}),
one list per portfolio, and only redraws in place (`redraw.py`). It never touches the registry.
The switches are re-created when a portfolio loads and Dash fires this callback for new
components, so an unchanged result stops here: otherwise each load would trigger a redraw.
"""

from __future__ import annotations

from dash import ALL, Input, Output, State, ctx
from dash.exceptions import PreventUpdate

from ui.portfolio import ids
from ui.portfolio.callbacks.select import open_id
from ui.portfolio.callbacks.trigger import clicked


def switched(stored: list[int], values: list, switch_ids: list[dict]) -> list[int]:
    """Stored exclusions updated by the switches on screen; members without a switch keep theirs."""
    on_screen = {sid["index"] for sid in switch_ids}
    off = {sid["index"] for sid, value in zip(switch_ids, values, strict=True) if not value}
    return sorted((set(stored) - on_screen) | off)


def toggle_strategy(values, _restore, switch_ids, open_data, excluded) -> dict:
    portfolio_id = open_id(open_data)
    if portfolio_id is None:
        raise PreventUpdate
    key = str(portfolio_id)
    stored = list((excluded or {}).get(key, []))
    if ctx.triggered_id == ids.RESTORE:
        if not clicked(ctx):
            raise PreventUpdate
        result: list[int] = []
    else:
        result = switched(stored, values, switch_ids)
    if result == sorted(stored):
        raise PreventUpdate
    return {**(excluded or {}), key: result}


def register(app) -> None:
    app.callback(Output(ids.STORE_EXCLUDED, "data"),
                 Input({"type": ids.INCLUDE_TYPE, "index": ALL}, "value"), Input(ids.RESTORE, "n_clicks"),
                 State({"type": ids.INCLUDE_TYPE, "index": ALL}, "id"), State(ids.STORE_OPEN, "data"),
                 State(ids.STORE_EXCLUDED, "data"), prevent_initial_call=True)(toggle_strategy)

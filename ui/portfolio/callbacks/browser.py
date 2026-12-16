"""Callbacks that run in the browser (`ui/assets/portfolio_v2.js`, namespace `pv2`): no server trip.

Hiding a line and picking a card used to redraw the whole screen on the server, about a second
each. Now they only restyle what is already on the page:

- `figure`: copies the server figure (`ids.STORE_FIGURE`) into the chart, with the hidden lines
  off and the other lines faded around the picked card, reading each trace's `meta.look`.
- `legend`: each chip's `aria-pressed` and `title` (both titles come in its `data-title-*`).
- `highlight`: the picked card's class, and the combined slot's when no strategy is picked.
- `excluded`: `pv2-excl` on the switched-off cards and legend chips (the CSS then shows each
  card's greyed chip and sparkline, drawn at load). The new numbers (KPIs, combined card,
  figure) and the restore bar come from the server (`redraw.py`).

The click on a card is handled by the same file (a listener on the page), which sets
`ids.STORE_HIGHLIGHT` directly.
"""

from __future__ import annotations

from dash import ALL, ClientsideFunction, Input, Output, State

from ui.portfolio import ids

CHIPS = {"type": ids.LEGEND_CHIP_TYPE, "index": ALL}
BOXES = {"type": ids.CARD_BOX_TYPE, "index": ALL}


def register(app) -> None:
    app.clientside_callback(
        ClientsideFunction(namespace="pv2", function_name="figure"),
        Output(ids.CHART, "figure"),
        Input(ids.STORE_FIGURE, "data"), Input(ids.STORE_HIDDEN, "data"), Input(ids.STORE_HIGHLIGHT, "data"),
        State(ids.STORE_OPEN, "data"), prevent_initial_call=True)
    app.clientside_callback(
        ClientsideFunction(namespace="pv2", function_name="legend"),
        Output(CHIPS, "aria-pressed"), Output(CHIPS, "title"),
        Input(ids.STORE_HIDDEN, "data"), State(CHIPS, "id"), State(CHIPS, "data-title-shown"),
        State(CHIPS, "data-title-hidden"), State(ids.STORE_OPEN, "data"), prevent_initial_call=True)
    app.clientside_callback(
        ClientsideFunction(namespace="pv2", function_name="highlight"),
        Output(BOXES, "className"), Output(ids.COMBINED_SLOT, "className"),
        Input(ids.STORE_HIGHLIGHT, "data"), State(BOXES, "id"), State(BOXES, "className"),
        prevent_initial_call=True)
    app.clientside_callback(
        ClientsideFunction(namespace="pv2", function_name="excluded"),
        Output(BOXES, "className", allow_duplicate=True), Output(CHIPS, "className"),
        Input(ids.STORE_EXCLUDED, "data"), State(BOXES, "id"), State(BOXES, "className"),
        State(CHIPS, "id"), State(CHIPS, "className"), State(ids.STORE_OPEN, "data"),
        prevent_initial_call=True)

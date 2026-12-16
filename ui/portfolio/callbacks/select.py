"""Opening a portfolio, in two phases, and drawing it.

Phase 1 (`open_portfolio`) reads the history only and sets `STORE_OPEN`; `render_history` draws
it at once. `STORE_OPEN` also starts phase 2 (`go_live`, the slow continuation), which sets
`STORE_LIVE`; `render_live` then draws again with the live part. They are two callbacks: Dash
holds a callback while one of its inputs waits on a running callback, and `STORE_LIVE` waits on
the slow phase 2, so `render_history` never waits for the live load. Stores flow one way:
select -> open -> live -> render.

Only these two redraw the whole screen (about a second in the browser: the cards hold
pattern-matching ids). Everything else changes props in place: an exclusion, the mode and the
period go through `redraw.py`; hidden lines and the picked card are applied in the browser
(`browser.py`).

The view stores are Inputs of both full redraws only as a guard: a change while a full redraw
is in flight makes Dash drop that older answer, which would otherwise land after the in-place
redraw and show the strategy switched on again. Fired by a view store, they stop at once.
"""

from __future__ import annotations

import logging
import time

from dash import Input, Output, State, ctx, html, no_update
from dash.exceptions import PreventUpdate

from core import portfolio as registry
from core import variantes
from ui.portfolio import ids, report_cache, texts
from ui.portfolio.figures import empty_figure
from ui.portfolio.sections import cards
from ui.portfolio.sections.chart import unit_options
from ui.portfolio.sections.topbar import StrategyChoice, capital_label, strategy_label
from ui.portfolio.view import ViewState, render
from ui.components.cartao import num

log = logging.getLogger(__name__)

SCREEN = (Output(ids.CARDS, "children"), Output(ids.KPIS, "children"),
          Output(ids.LEGEND, "children"), Output(ids.STORE_FIGURE, "data"))


def view_inputs() -> dict:
    """The stores that shape the drawing (grouped: one callback argument); see the guard above."""
    return dict(excluded=Input(ids.STORE_EXCLUDED, "data"), hidden=Input(ids.STORE_HIDDEN, "data"),
                highlighted=Input(ids.STORE_HIGHLIGHT, "data"), mode=Input(ids.MODE, "value"),
                pick=Input(ids.STORE_RANGE, "data"))


def fired_by(store: str, context) -> bool:
    """True when `store` (STORE_OPEN or STORE_LIVE) fired the redraw, not a view store."""
    return f"{store}.data" in context.triggered_prop_ids


def opened(portfolio_id: int | None) -> dict:
    # the nonce makes re-opening the same portfolio (after a change) a new value
    return {"portfolio_id": portfolio_id, "nonce": time.time_ns()}


def open_id(open_data: dict | None) -> int | None:
    return (open_data or {}).get("portfolio_id")


def messages(lines: list[str]) -> list:
    return [html.Div(line) for line in lines]


def open_portfolio(portfolio_id, _changed) -> tuple:
    """Read the history; a fresh pick clears the message line, a reload keeps the action's message."""
    if portfolio_id is None:
        return opened(None), []
    reloading = f"{ids.STORE_CHANGED}.data" in ctx.triggered_prop_ids
    try:
        report_cache.refresh(portfolio_id, with_live=False)
    except registry.MoedaMista as error:
        return opened(None), messages([texts.mixed_currency(error.moedas)])
    except Exception:
        log.exception("could not read portfolio %s", portfolio_id)
        return opened(None), messages([texts.LOAD_FAILED])
    return opened(portfolio_id), no_update if reloading else []


def go_live(open_data) -> tuple:
    portfolio_id = open_id(open_data)
    if portfolio_id is None:
        raise PreventUpdate
    try:
        entry = report_cache.refresh(portfolio_id, with_live=True)
    except registry.MoedaMista as error:
        return no_update, messages([texts.mixed_currency(error.moedas)])
    except Exception:
        log.exception("could not read the live part of portfolio %s", portfolio_id)
        return no_update, messages([texts.LOAD_FAILED])
    report = report_cache.report_for(portfolio_id)
    notices = [texts.notice_text(n.code, n.member) for n in report.warnings]
    live = {"portfolio_id": portfolio_id, "generation": entry.generation, "nonce": time.time_ns()}
    return live, messages(notices) if notices else no_update


def draw(open_data, view: dict) -> tuple:
    portfolio_id = open_id(open_data)
    try:
        return render(portfolio_id, ViewState(**view))
    except Exception:
        log.exception("could not draw portfolio %s", portfolio_id)
        # the empty column keeps the restore bar and combined slot that other callbacks write to
        return cards.render(None), [], [], empty_figure(texts.DRAW_FAILED, portfolio_id).to_dict()


def render_history(open_data, view: dict) -> tuple:
    if not fired_by(ids.STORE_OPEN, ctx):
        raise PreventUpdate
    return draw(open_data, view)


def render_live(_live, view: dict, open_data) -> tuple:
    if open_id(open_data) is None or not fired_by(ids.STORE_LIVE, ctx):
        raise PreventUpdate
    return draw(open_data, view)


def addable(members: set[int]) -> list[dict]:
    rows = [v for v in variantes.listar() if v["variante_id"] not in members]
    choices = [StrategyChoice(v["variante_id"], v["nome"], bool(variantes.plano_ativo(v["variante_id"])))
               for v in rows]
    return [{"label": strategy_label(c), "value": c.variant_id} for c in choices]


def fill_topbar(open_data) -> tuple:
    entry = report_cache.CACHE.get(open_id(open_data)) if open_id(open_data) is not None else None
    if entry is None:
        return "", capital_label("BRL"), addable(set()), unit_options("BRL")
    data = entry.data
    currency = data.currency or "BRL"
    capital = "" if data.capital is None else num(data.capital)
    members = {m.variant_id for m in data.members}
    return capital, capital_label(currency), addable(members), unit_options(currency)


def register(app) -> None:
    app.callback(Output(ids.STORE_OPEN, "data"), Output(ids.MESSAGE, "children"),
                 Input(ids.PORTFOLIO_SELECT, "value"), Input(ids.STORE_CHANGED, "data"),
                 prevent_initial_call=True)(open_portfolio)
    app.callback(Output(ids.STORE_LIVE, "data"), Output(ids.MESSAGE, "children", allow_duplicate=True),
                 Input(ids.STORE_OPEN, "data"), prevent_initial_call=True)(go_live)
    app.callback(output=list(SCREEN),
                 inputs=dict(open_data=Input(ids.STORE_OPEN, "data"), view=view_inputs()),
                 prevent_initial_call=True)(render_history)
    app.callback(output=[Output(o.component_id, o.component_property, allow_duplicate=True) for o in SCREEN],
                 inputs=dict(_live=Input(ids.STORE_LIVE, "data"), view=view_inputs(),
                             open_data=State(ids.STORE_OPEN, "data")),
                 prevent_initial_call=True)(render_live)
    app.callback(Output(ids.CAPITAL_INPUT, "value"), Output(ids.CAPITAL_LABEL, "children"),
                 Output(ids.ADD_SELECT, "options"), Output(ids.MODE, "options"),
                 Input(ids.STORE_OPEN, "data"), prevent_initial_call=True)(fill_topbar)

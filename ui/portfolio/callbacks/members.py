"""Top bar actions that change the registry: new portfolio, add or remove a strategy, save the capital.

Each change invalidates the portfolio's cached input and sets `STORE_CHANGED`, which reloads
the portfolio (`select.open_portfolio`) and refreshes the picker's strategy counts.
Exclusions (`exclude.py`) never come here: they do not touch the registry.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from dash import ALL, Input, Output, State, ctx, no_update
from dash.exceptions import PreventUpdate

from core import portfolio as registry
from ui.portfolio import ids, report_cache, texts
from ui.portfolio.callbacks.trigger import clicked
from ui.portfolio.capital_text import parse_capital
from ui.portfolio.sections.topbar import PortfolioChoice, portfolio_label

log = logging.getLogger(__name__)

HIDDEN = {"display": "none"}
SHOWN = {"display": "flex"}


def choices() -> list[dict]:
    rows = registry.listar()
    return [{"label": portfolio_label(PortfolioChoice(r["portfolio_id"], r["nome"], r["n_membros"])),
             "value": r["portfolio_id"]} for r in rows]


def create(name: str | None) -> tuple[int | None, str | None]:
    """(new portfolio id, message); the id is None when nothing was created."""
    if not (name or "").strip():
        return None, texts.NAME_REQUIRED
    try:
        return registry.criar(name.strip()), None
    except Exception:
        log.exception("could not create portfolio %r", name)
        return None, texts.SAVE_FAILED


def portfolio_choices(menu, _create, _changed, name, selected) -> tuple:
    """Picker options and value; also entering the screen re-reads the list (and the open one)."""
    trigger = ctx.triggered_id
    if trigger == "modo" and menu != ids.MENU_VALUE:
        raise PreventUpdate
    message = no_update
    if trigger == ids.CREATE:
        if not clicked(ctx):
            raise PreventUpdate
        created, message = create(name)
        selected = created or selected
        name = "" if created else name
    options = choices()
    known = [o["value"] for o in options]
    value = selected if selected in known else (known[0] if known else None)
    return options, value, name, [] if message is None else message


def toggle_form(_clicks, _options, style) -> tuple:
    """The "+" opens and closes the new-portfolio form; a new list (after creating) closes it."""
    opening = ctx.triggered_id == ids.NEW_TOGGLE and (style or HIDDEN) == HIDDEN
    return (SHOWN, "true") if opening else (HIDDEN, "false")


@dataclass(frozen=True)
class Outcome:
    """What an action did: whether the registry changed (then the screen reloads) and what to say."""

    saved: bool
    message: str | None = None


NOTHING = Outcome(saved=False)


def add(portfolio_id: int, variant_id: int | None) -> Outcome:
    if variant_id is None:
        return NOTHING
    try:
        registry.adicionar_variante(portfolio_id, variant_id)
    except registry.MoedaMista as error:
        log.warning("portfolio %s: strategy %s refused, mixed currency", portfolio_id, variant_id)
        return Outcome(saved=False, message=texts.mixed_currency(error.moedas))
    return Outcome(saved=True)


def remove(portfolio_id: int, variant_id: int | None) -> Outcome:
    if variant_id is None:
        return NOTHING
    try:
        registry.remover_variante(portfolio_id, variant_id)
    except ValueError:
        log.warning("removal of %s refused: portfolio %s is on", variant_id, portfolio_id)
        return Outcome(saved=False, message=texts.REMOVE_BLOCKED)
    return Outcome(saved=True)


def save_capital(portfolio_id: int, typed: str | None) -> Outcome:
    capital = parse_capital(typed)
    if capital is None:
        return Outcome(saved=False, message=texts.CAPITAL_INVALID)
    registry.definir_capital(portfolio_id, capital)
    return Outcome(saved=True)  # saved silently: the screen reloads with the new capital


def apply(trigger, portfolio_id: int, form: dict) -> Outcome:
    if trigger == ids.ADD_BUTTON:
        return add(portfolio_id, form["add"])
    if trigger == ids.REMOVE_CONFIRM:
        return remove(portfolio_id, form["removing"])
    return save_capital(portfolio_id, form["capital"])


def change_members(clicks: tuple, form: dict) -> tuple:
    """Add (ADD_BUTTON), remove (confirmed), save capital; reload only when the registry changed."""
    del clicks  # the trigger says which one fired
    portfolio_id = form["portfolio_id"]
    if portfolio_id is None or not clicked(ctx):
        raise PreventUpdate
    trigger = ctx.triggered_id
    try:
        outcome = apply(trigger, portfolio_id, form)
    except Exception:
        log.exception("portfolio %s: %s failed", portfolio_id, trigger)
        outcome = Outcome(saved=True, message=texts.SAVE_FAILED)  # state unknown: reload to show the truth
    message = [] if outcome.message is None else outcome.message
    if not outcome.saved:
        return no_update, message, no_update, no_update
    report_cache.invalidate(portfolio_id)
    changed = {"portfolio_id": portfolio_id, "nonce": time.time_ns()}
    picked = None if trigger == ids.ADD_BUTTON else no_update
    return changed, message, picked, member_exclusions(form["excluded"], portfolio_id)


def member_exclusions(excluded: dict | None, portfolio_id: int):
    """The exclusion store without ids that are no longer members (or `no_update` when none left):
    a strategy switched off and then removed would otherwise come back switched off when re-added."""
    key = str(portfolio_id)
    stored = list((excluded or {}).get(key, []))
    if not stored:
        return no_update
    current = {m["variante_id"] for m in registry.membros(portfolio_id)}
    kept = [v for v in stored if v in current]
    return no_update if kept == stored else {**excluded, key: kept}


def ask_remove(_clicks, portfolio_id) -> tuple:
    if portfolio_id is None or not clicked(ctx):
        raise PreventUpdate
    variant_id = ctx.triggered_id["index"]
    entry = report_cache.CACHE.get(portfolio_id)
    names = {m.variant_id: m.name for m in entry.data.members} if entry else {}
    return variant_id, True, texts.REMOVE_CONFIRM.format(name=names.get(variant_id, ""))


def register(app) -> None:
    app.callback(Output(ids.PORTFOLIO_SELECT, "options"), Output(ids.PORTFOLIO_SELECT, "value"),
                 Output(ids.NEW_NAME, "value"), Output(ids.MESSAGE, "children", allow_duplicate=True),
                 Input("modo", "value"), Input(ids.CREATE, "n_clicks"), Input(ids.STORE_CHANGED, "data"),
                 State(ids.NEW_NAME, "value"), State(ids.PORTFOLIO_SELECT, "value"),
                 prevent_initial_call=True)(portfolio_choices)
    app.callback(Output(ids.NEW_FORM, "style"), Output(ids.NEW_TOGGLE, "aria-expanded"),
                 Input(ids.NEW_TOGGLE, "n_clicks"), Input(ids.PORTFOLIO_SELECT, "options"),
                 State(ids.NEW_FORM, "style"), prevent_initial_call=True)(toggle_form)
    clicks = (Input(ids.ADD_BUTTON, "n_clicks"), Input(ids.REMOVE_CONFIRM, "submit_n_clicks"),
              Input(ids.CAPITAL_SAVE, "n_clicks"))
    form = dict(portfolio_id=State(ids.PORTFOLIO_SELECT, "value"), add=State(ids.ADD_SELECT, "value"),
                capital=State(ids.CAPITAL_INPUT, "value"), removing=State(ids.STORE_REMOVING, "data"),
                excluded=State(ids.STORE_EXCLUDED, "data"))
    app.callback(output=[Output(ids.STORE_CHANGED, "data"),
                         Output(ids.MESSAGE, "children", allow_duplicate=True),
                         Output(ids.ADD_SELECT, "value"),
                         Output(ids.STORE_EXCLUDED, "data", allow_duplicate=True)],
                 inputs=dict(clicks=clicks, form=form), prevent_initial_call=True)(change_members)
    app.callback(Output(ids.STORE_REMOVING, "data"), Output(ids.REMOVE_CONFIRM, "displayed"),
                 Output(ids.REMOVE_CONFIRM, "message"),
                 Input({"type": ids.REMOVE_TYPE, "index": ALL}, "n_clicks"),
                 State(ids.PORTFOLIO_SELECT, "value"), prevent_initial_call=True)(ask_remove)

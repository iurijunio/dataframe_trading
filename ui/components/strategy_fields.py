"""Pieces of the strategy parameter fields that `controls.campos_da_estrategia` builds.

A parameter whose schema carries `opcoes` (labels for the values min..max) is a
category, like the exit mode: it shows as a dropdown, and mining it always sweeps
every option, so its de/passo/ate range stays hidden. It keeps the same component
ids as a numeric field ({"type": "val"} and {"type": "opt"}): every callback that
reads or writes parameter values works unchanged.
"""

from __future__ import annotations

from dash import dcc, html

from ui import texts

from .cartao import dica

# an integer with at most this many values is a category (e.g. `saida`, 0 to 3):
# default x 3 would cut modes off; with default 0 the range became 0 to 0
FEW_VALUES = 10


def default_until(meta: dict, value):
    """The mining range's upper bound suggested before the user touches it."""
    if meta.get("tipo") == "int" and meta.get("step"):
        count = round((meta["max"] - meta["min"]) / meta["step"]) + 1
        if count <= FEW_VALUES:
            return meta["max"]
    return min(meta["max"], value * 3)


def _label(text: str, hint: str | None):
    if not hint:
        return html.Label(text, className="fld-label")
    return html.Span([html.Label(text, className="fld-label"), dica(hint)], className="fld-rot")


def _hidden_cell(pid: str, key: str, value):
    return dcc.Input(id={"type": "opt", "p": pid, "k": key}, type="number", value=value,
                     style={"display": "none"})


def choice_field(pid: str, meta: dict, value, mined_range: dict, on: bool):
    """Dropdown field for a category parameter.

    `mined_range` holds "de" and "ate" (from a saved mining, else min..max); the
    step is always 1. Ticking "minerar" hides the dropdown and shows that every
    option will be swept."""
    first = int(meta["min"])
    options = [{"label": text, "value": first + i} for i, text in enumerate(meta["opcoes"])]
    return html.Div([
        html.Div([_label(meta["label"], meta.get("dica")),
                  dcc.Checklist(id={"type": "opt-on", "p": pid},
                                options=[{"label": "minerar", "value": "on"}],
                                value=["on"] if on else [], className="opt-toggle")],
                 className="fld-top"),
        html.Div(dcc.Dropdown(id={"type": "val", "p": pid}, value=value, options=options,
                              clearable=False, searchable=False, className="dd"),
                 id={"type": "valwrap", "p": pid}),
        None,
        html.Div([html.Div(texts.ALL_OPTIONS, className="inp"),
                  _hidden_cell(pid, "de", mined_range["de"]),
                  _hidden_cell(pid, "passo", 1),
                  _hidden_cell(pid, "ate", mined_range["ate"])],
                 id={"type": "optrow", "p": pid}, className="opt", style={"display": "none"}),
    ], className="fld")

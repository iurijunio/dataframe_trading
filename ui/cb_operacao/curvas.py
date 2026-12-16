"""Operação: callbacks of the result × expected charts."""
from __future__ import annotations

import time

import duckdb
from dash import Input, Output, no_update
from dash.exceptions import PreventUpdate

from ..components import operacao_panel as OP

from .dados import _visivel
from .montagem import ler_curvas

_ESCONDE = {"display": "none"}
# the charts are drawn hidden or narrow: frame them again once they have width
FIT_JS = """['av-op-curva', 'av-op-curva-real', 'av-op-curva-demo']
    .forEach(function (id) {
        window.dash_clientside.set_props(id,
            {timeScaleAction: {action: 'fitContent', nonce: Date.now()}});
    });"""


def desenhar(pid, por_variante: bool, lig) -> tuple:
    """(3 series, 3 notes, variant list style, demo column style)."""
    lista = {} if por_variante else _ESCONDE
    if por_variante and lig is None:
        return ([],) * 3 + ("escolha a variante",) * 3 + (lista, no_update)
    curvas, demo_ligada = ler_curvas(pid, lig if por_variante else None)
    series = tuple(OP.curva_series(curvas[o], cor) for o, _t, cor, _s in OP.PARTES)
    notas = tuple(OP.curva_nota(curvas[o]) for o, *_ in OP.PARTES)
    return series + notas + (lista, {} if demo_ligada else _ESCONDE)


def register(app):
    sufixos = [s for *_, s in OP.PARTES]

    @app.callback(
        *[Output(f"av-op-curva{s}", "series") for s in sufixos],
        *[Output(f"av-op-curva-nota{s}", "children") for s in sufixos],
        Output("av-op-curva-variante-caixa", "style"),
        Output("av-op-curva-col-demo", "style"),
        Output("av-op-curva-enquadrar", "data"),
        Input("av-op-versao", "data"),
        Input("av-op-portfolio", "value"),
        Input("av-op-curva-modo", "value"),
        Input("av-op-curva-variante", "value"),
        Input("av-op-acao-versao", "data"),
        Input("av-subtela", "value"),
        Input("modo", "value"),
    )
    def curva_op(_versao, pid, modo_curva, lig, _acoes, qual, modo):
        if not _visivel(qual, modo) or pid is None:
            raise PreventUpdate
        try:
            saida = desenhar(pid, modo_curva == "variante", lig)
        except (duckdb.Error, RuntimeError):
            raise PreventUpdate
        return saida + (time.time(),)

    app.clientside_callback(
        "function (nonce) { if (nonce) { setTimeout(function () {" + FIT_JS
        + "}, 350); } return window.dash_clientside.no_update; }",
        Output("av-op-curva-caixa", "role"),
        Input("av-op-curva-enquadrar", "data"),
        prevent_initial_call=True,
    )

"""Operação: the three result × expected charts (paper, real, demo)."""
from __future__ import annotations

from datetime import datetime, time

import dash_tvlwc
from dash import dcc, html

from ... import theme as T
from ...data import to_epoch
from .. import ordens_panel as OR

from .base import _FAIXAS, _rs

# (origin, chart title, line colour, id suffix)
PARTES = (("papel", "Papel", T.POS, ""), ("real", "Real", "#fbbf24", "-real"),
          ("demo", "Demo", "#22d3ee", "-demo"))
_FAIXA_COR = "rgba(34,228,255,.55)"


def _linha(ident, tempos, valores, cor_, largura=1, estilo=0, ultimo=False):
    pts = [{"time": t, "value": round(float(v), 2)}
           for t, v in zip(tempos, valores) if v is not None]
    return {"id": ident, "type": "line", "data": pts,
            "options": {"color": cor_, "lineWidth": largura, "lineStyle": estilo,
                        "priceLineVisible": False, "lastValueVisible": ultimo,
                        "pointMarkersVisible": len(pts) < 3,
                        "priceFormat": {"type": "price", "precision": 0,
                                        "minMove": 1}},
            "pane": 0}


def curva_series(c: dict, cor_=T.POS) -> list[dict]:
    """The accumulated result with the band (dotted p10/p90) and the dashed
    median. Lines, not an area: the chart cannot paint between two series."""
    tempos = [to_epoch(datetime.combine(d, time()))
              for d in c.get("dias") or []]
    if not tempos:
        return []
    out = []
    if c.get("p90") and c.get("p10"):
        out.append(_linha("p90", tempos, c["p90"], _FAIXA_COR, 1, 1))
        out.append(_linha("p10", tempos, c["p10"], _FAIXA_COR, 1, 1))
    if c.get("mediana"):
        out.append(_linha("mediana", tempos, c["mediana"], T.MUTED, 1, 2))
    linha = _linha("papel", tempos, c.get("papel") or [], cor_, 2, 0, True)
    linha["priceLines"] = [{"price": 0, "color": T.LINE, "lineWidth": 1,
                            "lineStyle": 0, "axisLabelVisible": False,
                            "title": ""}]
    out.append(linha)
    return out


def curva_nota(c: dict) -> str:
    n = len(c.get("dias") or [])
    if not n:
        return c.get("aviso") or "sem pregões"
    partes = [f"{n} {'pregão' if n == 1 else 'pregões'}"]
    d = c.get("diferenca_mediana")
    if d is not None:
        partes.append(f"{'+' if d > 0 else ''}{_rs(d).lstrip('+')} vs mediana")
    if c.get("faixa_atual"):
        partes.append(_FAIXAS[c["faixa_atual"]])
    if c.get("aviso"):
        partes.append(c["aviso"])
    return " · ".join(partes)


def _coluna(origem, titulo, cor_, sufixo, opcoes_grafico):
    return html.Div([
        html.Div([html.B(titulo, style={"color": cor_}),
                  html.Span(id=f"av-op-curva-nota{sufixo}",
                            className="op-curva-nota")],
                 className="op-curva-titulo"),
        html.Div(dash_tvlwc.Tvlwc(id=f"av-op-curva{sufixo}", series=[],
                                  chartOptions=opcoes_grafico, height="100%"),
                 id=f"av-op-curva-caixa{sufixo}", className="op-curva"),
    ], id=f"av-op-curva-col-{origem}", className="op-curva-col")


def _legenda():
    def item(classe, cor_, texto):
        return html.Span([html.I(className=classe, style={"borderColor": cor_}),
                          texto])
    return html.Div([
        item("op-traco", T.POS, "resultado"),
        item("op-traco op-traco-ponto", _FAIXA_COR, "faixa p10–p90"),
        item("op-traco op-traco-tracejado", T.MUTED, "mediana esperada"),
    ], className="op-curva-legenda")


def _controles():
    """The toggle stays at the far right; the variant list opens to its left."""
    return (
        html.Div(dcc.Dropdown(id="av-op-curva-variante", clearable=False,
                              className="dd op-dd-curva",
                              placeholder="variante…"),
                 id="av-op-curva-variante-caixa", style={"display": "none"}),
        dcc.RadioItems(id="av-op-curva-modo", value="portfolio",
                       className="pg-tf op-tfs",
                       options=[{"label": "Portfólio", "value": "portfolio"},
                                {"label": "Por variante", "value": "variante"}]),
    )


def bloco_curvas(opcoes_grafico):
    return html.Div([
        OR.subtitulo("Resultado × esperado", "Acumulado desde o plano em vigor "
                     "contra a faixa da Candidata, ajustada aos contratos de "
                     "cada conta. No portfólio a faixa é estimada. Bom: linha "
                     "entre os pontilhados. Ruim: abaixo do p10 por vários "
                     "pregões.", *_controles()),
        html.Div([_coluna(*p, opcoes_grafico) for p in PARTES],
                 className="op-curvas"),
        _legenda(),
    ], className="op-aval-curva")

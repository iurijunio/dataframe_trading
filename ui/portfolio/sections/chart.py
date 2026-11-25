"""The chart block of Portfolio v2: header controls, legend row and the equity `dcc.Graph`.

`render(currency)` returns the children of the chart panel. It is a static shell: the
callbacks fill `ids.CHART` (figure), `ids.LEGEND` (chips from `legend.render`) and
`ids.ZOOM_LABEL`, and read `ids.MODE`, `ids.RANGE` and `ids.ZOOM_RESET`.
"""

from __future__ import annotations

from dash import dcc, html

from ui.components.cartao import dica, simbolo_moeda
from ui.portfolio import ids, texts
from ui.portfolio.figures import empty_figure
from ui.portfolio.icons import icon

GRAPH_CONFIG = {"displayModeBar": False, "responsive": True}


def unit_options(currency: str) -> list[dict]:
    return [{"label": texts.UNIT_PCT, "value": "pct"}, {"label": simbolo_moeda(currency), "value": "money"}]


def unit_switch(currency: str) -> html.Div:
    radios = dcc.RadioItems(id=ids.MODE, options=unit_options(currency), value="pct", inline=True,
                            className="pv2-seg")
    return html.Div(radios, role="group", **{"aria-label": texts.UNIT_ARIA})


def range_pills() -> html.Div:
    options = [{"label": label, "value": key} for key, label in texts.RANGES.items()]
    radios = dcc.RadioItems(id=ids.RANGE, options=options, value=None, inline=True, className="pv2-pills")
    return html.Div(radios, role="group", **{"aria-label": texts.PERIOD_ARIA})


def zoom_controls() -> list:
    label = html.Span([icon("zoom", 13), html.Span(texts.PERIOD_ALL, id=ids.ZOOM_LABEL)],
                      className="pv2-zoomlab", title=texts.PERIOD_SHOWN)
    reset = html.Button(icon("reset", 15), id=ids.ZOOM_RESET, n_clicks=0, className="pv2-icbtn pv2-zoomreset",
                        title=texts.RESET_ZOOM, **{"aria-label": texts.RESET_ZOOM})
    return [label, reset]


def header(currency: str) -> html.Div:
    title = html.H2(texts.CHART_TITLE, className="pv2-panel-title")
    return html.Div([title, dica(texts.CHART_TIP), html.Span(className="pv2-spacer"), unit_switch(currency),
                     range_pills(), *zoom_controls()], className="pv2-chart-top")


def chart_key() -> html.Span:
    keys = ((texts.KEY_HISTORY, "pv2-k-thin"), (texts.KEY_LIVE, "pv2-k-thick"),
            (texts.KEY_BAND, "pv2-k-band"))
    items = [html.Span([html.I(className=cls), text]) for text, cls in keys]
    return html.Span(items, className="pv2-chart-key")


def legend_row() -> html.Div:
    chips = html.Div(id=ids.LEGEND, className="pv2-leg-scroll", role="group",
                     **{"aria-label": texts.LEGEND_ARIA})
    return html.Div([chips, chart_key()], className="pv2-chart-leg")


def render(currency: str = "BRL") -> list:
    graph = dcc.Graph(id=ids.CHART, figure=empty_figure(texts.CHART_EMPTY_NO_MEMBERS), config=GRAPH_CONFIG,
                      className="pv2-graph")
    tools = html.Div([header(currency), legend_row()], id=ids.CHART_TOOLS)
    return [tools, html.Div(graph, className="pv2-chart-wrap")]

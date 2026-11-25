"""The whole Portfolio v2 screen (mockup 3c): top bar, then the cards column beside KPIs and chart.

`panel()` starts hidden and empty; the callbacks show it and fill each section from a report.
The stores `ids.STORE_EXCLUDED` and `ids.STORE_OPEN` live in `ui/app.py` (they outlive the panel).
"""

from __future__ import annotations

from dash import dcc, html

from ui.portfolio import ids, texts
from ui.portfolio.sections import cards, chart, kpis, topbar


def stores() -> list:
    return [
        dcc.Store(id=ids.STORE_HIDDEN, data={}),
        dcc.Store(id=ids.STORE_HIGHLIGHT, data=None),
        dcc.Store(id=ids.STORE_REMOVING, data=None),
        dcc.Store(id=ids.STORE_CHANGED, data=None),
        dcc.Store(id=ids.STORE_LIVE, data=None),
        dcc.Store(id=ids.STORE_RANGE, data=None),
        dcc.Store(id=ids.STORE_FIGURE, data=None),
        dcc.ConfirmDialog(id=ids.REMOVE_CONFIRM, message=""),
    ]


def right_column() -> html.Div:
    strip = html.Section(kpis.render(None), id=ids.KPIS, className="pv2-kpis",
                         **{"aria-label": texts.KPIS_ARIA})
    graph = html.Section(chart.render(), className="pv2-panel pv2-chartp", **{"aria-label": texts.CHART_ARIA})
    return html.Div(html.Div([strip, graph], className="pv2-right"), className="pv2-col")


def panel() -> html.Div:
    bar = html.Header(html.Div(topbar.render((), None, None, "BRL", ()), id=ids.TOPBAR, className="pv2-ctrl"),
                      className="pv2-top")
    column = html.Aside(cards.render(None), id=ids.CARDS, className="pv2-col pv2-left",
                        **{"aria-label": texts.CARDS_ARIA})
    grid = html.Div([column, right_column()], className="pv2-grid")
    body = html.Div([bar, html.Div(id=ids.MESSAGE, className="pv2-message", role="status"), grid],
                    className="pv2-app")
    return html.Div([body, *stores()], id=ids.PANEL, className="pv2", style={"display": "none"})

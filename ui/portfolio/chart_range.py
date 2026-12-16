"""The chart period: the window of each pill (Tudo / 2 anos / 1 ano / No ar) and the zoom label text.

The pick is stored as `{"key", "rev"}`. `rev` goes into the figure's `uirevision`: plotly keeps a
drag zoom while `uirevision` stays the same, so a new pick (or pressing the same pill again after
dragging) must change it to be applied. Re-rendering for an exclusion keeps `rev`, and the zoom.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from plotly import graph_objects

from core.portfolio.analysis.report import PortfolioReport
from ui.portfolio import texts
from ui.portfolio.sections.metric_format import day
from ui.portfolio.sections.spark import span_of

ALL = "all"
DAYS_BACK = {"2y": 730, "1y": 365}


def window(report: PortfolioReport, key: str | None) -> tuple[datetime, datetime] | None:
    """Start and end of the pill's period; None means the whole curve (autorange)."""
    span = span_of(report)
    if span is None or key in (None, ALL):
        return None
    if key == "live":
        cut = report.combined.cut if report.combined else None
        return (cut, span.end) if cut else None
    back = DAYS_BACK.get(key)
    if back is None:
        return None
    return max(span.start, span.end - timedelta(days=back)), span.end


def next_pick(key: str, previous: dict | None) -> dict:
    return {"key": key, "rev": int((previous or {}).get("rev") or 0) + 1}


def apply(fig: graph_objects.Figure, report: PortfolioReport, pick: dict | None) -> None:
    """Put the picked period and its revision on a drawn figure (empty figures have no x axis)."""
    if not fig.data:
        return
    pick = pick or {}
    fig.update_layout(uirevision=f"{report.portfolio_id}:{pick.get('rev') or 0}")
    span = window(report, pick.get("key"))
    if span is not None:
        fig.update_xaxes(range=list(span), autorange=False)


def window_text(span: tuple[datetime, datetime] | None) -> str:
    if span is None:
        return texts.PERIOD_ALL
    return texts.PERIOD_SPAN.format(start=day(span[0]), end=day(span[1]))


def relayout_text(relayout: dict | None) -> str | None:
    """Zoom label for a user zoom (drag, range slider, double click); None when it is not a zoom."""
    if not relayout:
        return None
    if relayout.get("xaxis.autorange"):
        return texts.PERIOD_ALL
    edges = relayout.get("xaxis.range") or [relayout.get("xaxis.range[0]"), relayout.get("xaxis.range[1]")]
    if len(edges) != 2 or None in edges:
        return None
    start, end = (date.fromisoformat(str(edge)[:10]) for edge in edges)
    return texts.PERIOD_SPAN.format(start=start.strftime("%d/%m/%Y"), end=end.strftime("%d/%m/%Y"))

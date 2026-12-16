"""The equity chart of the Portfolio v2 screen: one line per strategy plus the combined one.

Same visual language as the Walk-Forward curve (`ui/components/wfa_panel.py::curva`): the
part after the cut is the live ("no ar") continuation, painted over a yellow band.

The figure is drawn once per data change with every line visible and no card picked. Hiding a
line and picking a card happen in the browser (`ui/assets/portfolio_v2.js`), which only reads
what each trace carries in `meta`: its line key and its `look` (opacity normal and faded, width
normal and picked). The values live here; the browser never decides a style. Member cut lines
are shapes named `CUT_PREFIX + key`, so the browser hides them with their line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from plotly import graph_objects

from core.portfolio.analysis.contracts import MemberState
from core.portfolio.analysis.curves import Curve
from core.portfolio.analysis.report import MemberReport, PortfolioReport, has_capital
from ui import theme
from ui.components.analytics_charts import BASE, EIXO
from ui.components.cartao import simbolo_moeda
from ui.portfolio import texts
from ui.portfolio.palette import OFF_COLOR, member_color

COMBINED_KEY = "combined"  # line key of the combined curve; members use str(variant_id)
MODES = ("pct", "money")
FADED = 0.25  # other members while one card is highlighted
COMBINED_FADED = 0.55  # combined line while a member card is highlighted
BAND_FILL = "rgba(255,201,60,.07)"
CUT_PREFIX = "pv2-cut:"  # shape name of a member's own cut line, followed by its line key


@dataclass(frozen=True)
class LineStyle:
    history_color: str
    live_color: str
    history_width: float
    live_width: float
    history_opacity: float
    faded: float  # whole-line opacity factor while another card is picked
    picked_widths: tuple[float, float] | None = None  # (history, live) widths when its card is picked


@dataclass(frozen=True)
class Line:
    key: str
    name: str
    curve: Curve
    style: LineStyle


def values(curve: Curve, mode: str) -> tuple[float, ...]:
    return curve.pct if mode == "pct" else curve.money


def live_start(curve: Curve) -> int | None:
    """Index of the last point at or before the cut, when some point comes after it."""
    if curve.cut is None or not curve.ts or curve.ts[-1] <= curve.cut:
        return None
    return max(i for i, ts in enumerate(curve.ts) if ts <= curve.cut)


def hover(name: str, mode: str, currency: str) -> str:
    value = "%{y:.1f}%" if mode == "pct" else simbolo_moeda(currency) + " %{y:,.2f}"
    return f"{name}<br>%{{x|%d/%m/%Y %H:%M}}<br>{value}<extra></extra>"


def look(opacity: float, faded: float, width: float | None = None, picked_width: float | None = None) -> dict:
    """What the browser needs to restyle a trace: opacity normal/faded, line width normal/picked."""
    return {"opacity": opacity, "faded": round(opacity * faded, 4), "width": width,
            "picked_width": width if picked_width is None else picked_width}


def scatter(line: Line, part: str, span: slice, mode: str, currency: str) -> graph_objects.Scatter:
    history = part == "history"
    style = line.style
    opacity = style.history_opacity if history else 1.0
    width = style.history_width if history else style.live_width
    picked = style.picked_widths[0 if history else 1] if style.picked_widths else None
    return graph_objects.Scatter(
        x=line.curve.ts[span], y=values(line.curve, mode)[span], mode="lines", name=line.name,
        meta={"line": line.key, "part": part, "look": look(opacity, style.faded, width, picked)},
        line=dict(color=style.history_color if history else style.live_color, width=width),
        opacity=opacity, hovertemplate=hover(line.name, mode, currency),
    )


def cut_marker(line: Line, index: int, mode: str) -> graph_objects.Scatter:
    return graph_objects.Scatter(
        x=[line.curve.ts[index]], y=[values(line.curve, mode)[index]], mode="markers",
        meta={"line": line.key, "part": "cut", "look": look(1.0, line.style.faded)}, hoverinfo="skip",
        marker=dict(size=7, color=theme.GROUND, line=dict(color=line.style.live_color, width=1.6)),
    )


def line_traces(line: Line, mode: str, currency: str) -> list[graph_objects.Scatter]:
    """History faded; live from the last point at/before the cut, so the line has no gap."""
    start = live_start(line.curve)
    if start is None:
        traces = [scatter(line, "history", slice(None), mode, currency)]
        cut_at = len(line.curve.ts) - 1 if line.curve.cut is not None else None
    else:
        traces = [scatter(line, "history", slice(0, start + 1), mode, currency),
                  scatter(line, "live", slice(start, None), mode, currency)]
        cut_at = start
    if cut_at is not None:
        traces.append(cut_marker(line, cut_at, mode))
    return traces


def excluded_trace(member: MemberReport, mode: str, currency: str) -> graph_objects.Scatter:
    return graph_objects.Scatter(
        x=member.curve.ts, y=values(member.curve, mode), mode="lines", name=member.name,
        meta={"line": str(member.variant_id), "part": "excluded", "look": look(0.55, 1.0, 1.0)},
        opacity=0.55, line=dict(color=OFF_COLOR, width=1, dash="dot"),
        hovertemplate=hover(f"{member.name} ({texts.EXCLUDED})", mode, currency),
    )


def member_style(position: int) -> LineStyle:
    color = member_color(position)
    return LineStyle(color, color, 1.0, 1.2, 0.45, FADED, (1.4, 2.2))


def drawable(member: MemberReport) -> bool:
    return member.state == MemberState.OK and member.curve is not None and bool(member.curve.ts)


def member_traces(report: PortfolioReport, mode: str) -> list[graph_objects.Scatter]:
    traces: list[graph_objects.Scatter] = []
    for position, member in enumerate(report.members):
        if not drawable(member):
            continue
        if member.excluded:
            traces.append(excluded_trace(member, mode, report.currency))
            continue
        style = member_style(position)
        line = Line(str(member.variant_id), member.name, member.curve, style)
        traces += line_traces(line, mode, report.currency)
    return traces


def combined_curve(report: PortfolioReport) -> Curve | None:
    curve = report.combined.curve if report.combined is not None else None
    return curve if curve is not None and curve.ts else None


def combined_traces(report: PortfolioReport, mode: str) -> list[graph_objects.Scatter]:
    curve = combined_curve(report)
    if curve is None:
        return []
    style = LineStyle(theme.INK, theme.WARN, 1.6, 1.8, 0.8, COMBINED_FADED)
    return line_traces(Line(COMBINED_KEY, texts.COMBINED_NAME, curve, style), mode, report.currency)


def add_live_band(fig: graph_objects.Figure, curve: Curve) -> None:
    """Yellow band, dashed line and "NO AR" mark from the combined cut to the last point."""
    fig.add_vrect(x0=curve.cut, x1=curve.ts[-1], fillcolor=BAND_FILL, line_width=0, layer="below")
    fig.add_vline(x=curve.cut, line=dict(color=theme.WARN, width=1.2, dash="dash"))
    fig.add_annotation(x=curve.cut, y=1, xref="x", yref="paper", xanchor="left", yanchor="top",
                       showarrow=False, text=texts.CHART_LIVE_MARK, font=dict(color=theme.WARN, size=10))


def add_member_cuts(fig: graph_objects.Figure, report: PortfolioReport, combined_cut: datetime | None) -> None:
    """A faint dashed line at each included strategy's own cut, when it has live."""
    for member in report.members:
        if not drawable(member) or member.excluded:
            continue
        if live_start(member.curve) is not None and member.cut != combined_cut:
            fig.add_vline(x=member.cut, opacity=0.35, name=CUT_PREFIX + str(member.variant_id),
                          line=dict(color=theme.WARN, width=1, dash="dash"))


def style_layout(fig: graph_objects.Figure, report: PortfolioReport, mode: str) -> None:
    pct = mode == "pct"
    axis_y = dict(**EIXO, ticksuffix="%" if pct else "",
                  tickprefix="" if pct else simbolo_moeda(report.currency) + " ")
    slider = dict(visible=True, bgcolor=theme.SURFACE_2, bordercolor=theme.LINE, thickness=0.08)
    fig.update_layout(
        **{**BASE, "margin": dict(l=10, r=10, t=18, b=10)}, hovermode="x unified",
        uirevision=report.portfolio_id, xaxis=dict(**EIXO, type="date", rangeslider=slider),
        yaxis=axis_y, meta={"all_hidden": message_annotation(texts.CHART_EMPTY_ALL_HIDDEN)},
    )
    base = 0.0 if pct else report.capital
    if base is not None and (pct or report.combined is not None):
        fig.add_hline(y=base, line=dict(color=theme.LINE, width=1, dash="dot"))


def message_annotation(message: str) -> dict:
    """A centred grey note; the browser adds the "all hidden" one when the legend hides every line."""
    return dict(text=message, showarrow=False, xref="paper", yref="paper", x=0.5, y=0.5,
                font=dict(color=theme.MUTED, size=12))


def empty_figure(message: str, portfolio_id: int | None = None) -> graph_objects.Figure:
    fig = graph_objects.Figure()
    fig.update_layout(**BASE, uirevision=portfolio_id, xaxis=dict(visible=False),
                      yaxis=dict(visible=False), annotations=[message_annotation(message)])
    return fig


def empty_message(report: PortfolioReport) -> str | None:
    """Why there is nothing to draw, before looking at what the legend hides."""
    if not report.members:
        return texts.CHART_EMPTY_NO_MEMBERS
    if not has_capital(report.capital):  # every line is drawn on the portfolio capital
        return texts.CHART_EMPTY_NO_CAPITAL
    ready = [m for m in report.members if drawable(m)]
    if not ready:
        return texts.CHART_EMPTY_NO_TRADES
    if all(m.excluded for m in ready):
        return texts.CHART_EMPTY_NONE_INCLUDED
    return None


def equity_figure(report: PortfolioReport, mode: str) -> graph_objects.Figure:
    """Equity curves in `mode` "pct" (Curve.pct) or "money" (Curve.money), every line shown.

    Line keys (`meta["line"]`) are str(variant_id) or COMBINED_KEY, the legend chips' keys.
    """
    if mode not in MODES:
        raise ValueError(f"unknown chart mode: {mode!r}")
    message = empty_message(report)
    if message is not None:
        return empty_figure(message, report.portfolio_id)
    fig = graph_objects.Figure(member_traces(report, mode) + combined_traces(report, mode))
    style_layout(fig, report, mode)
    combined = combined_curve(report)
    has_band = combined is not None and live_start(combined) is not None
    add_member_cuts(fig, report, combined.cut if has_band else None)
    if has_band:
        add_live_band(fig, combined)
    return fig

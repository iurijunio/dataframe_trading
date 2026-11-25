"""The equity chart of the Portfolio v2 screen: one line per strategy plus the combined one.

Same visual language as the Walk-Forward curve (`ui/components/wfa_panel.py::curva`): the
part after the cut is the live ("no ar") continuation, painted over a yellow band.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from plotly import graph_objects

from core.portfolio.analysis.contracts import MemberState
from core.portfolio.analysis.curves import Curve
from core.portfolio.analysis.report import MemberReport, PortfolioReport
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


@dataclass(frozen=True)
class LineStyle:
    history_color: str
    live_color: str
    history_width: float
    live_width: float
    history_opacity: float
    opacity: float  # whole line (highlight fade); 1 when nothing fades it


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


def scatter(line: Line, part: str, span: slice, mode: str, currency: str) -> graph_objects.Scatter:
    history = part == "history"
    style = line.style
    return graph_objects.Scatter(
        x=line.curve.ts[span], y=values(line.curve, mode)[span], mode="lines",
        name=line.name, meta={"line": line.key, "part": part},
        line=dict(color=style.history_color if history else style.live_color,
                  width=style.history_width if history else style.live_width),
        opacity=style.opacity * (style.history_opacity if history else 1.0),
        hovertemplate=hover(line.name, mode, currency),
    )


def cut_marker(line: Line, index: int, mode: str) -> graph_objects.Scatter:
    return graph_objects.Scatter(
        x=[line.curve.ts[index]], y=[values(line.curve, mode)[index]], mode="markers",
        meta={"line": line.key, "part": "cut"}, hoverinfo="skip", opacity=line.style.opacity,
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
        meta={"line": str(member.variant_id), "part": "excluded"}, opacity=0.55,
        line=dict(color=OFF_COLOR, width=1, dash="dot"),
        hovertemplate=hover(f"{member.name} ({texts.EXCLUDED})", mode, currency),
    )


def member_style(position: int, member: MemberReport, highlighted: int | None) -> LineStyle:
    color = member_color(position)
    picked = highlighted == member.variant_id
    fade = FADED if highlighted is not None and not picked else 1.0
    return LineStyle(color, color, 1.4 if picked else 1.0, 2.2 if picked else 1.2, 0.45, fade)


def drawable(member: MemberReport) -> bool:
    return member.state == MemberState.OK and member.curve is not None and bool(member.curve.ts)


def member_traces(report: PortfolioReport, mode: str, hidden: frozenset[str],
                  highlighted: int | None) -> list[graph_objects.Scatter]:
    traces: list[graph_objects.Scatter] = []
    for position, member in enumerate(report.members):
        if not drawable(member) or str(member.variant_id) in hidden:
            continue
        if member.excluded:
            traces.append(excluded_trace(member, mode, report.currency))
            continue
        style = member_style(position, member, highlighted)
        line = Line(str(member.variant_id), member.name, member.curve, style)
        traces += line_traces(line, mode, report.currency)
    return traces


def combined_curve(report: PortfolioReport) -> Curve | None:
    curve = report.combined.curve if report.combined is not None else None
    return curve if curve is not None and curve.ts else None


def combined_traces(report: PortfolioReport, mode: str, hidden: frozenset[str],
                    highlighted: int | None) -> list[graph_objects.Scatter]:
    curve = combined_curve(report)
    if curve is None or COMBINED_KEY in hidden:
        return []
    opacity = COMBINED_FADED if highlighted is not None else 1.0
    style = LineStyle(theme.INK, theme.WARN, 1.6, 1.8, 0.8, opacity)
    return line_traces(Line(COMBINED_KEY, texts.COMBINED_NAME, curve, style), mode, report.currency)


def add_live_band(fig: graph_objects.Figure, curve: Curve) -> None:
    """Yellow band, dashed line and "NO AR" mark from the combined cut to the last point."""
    fig.add_vrect(x0=curve.cut, x1=curve.ts[-1], fillcolor=BAND_FILL, line_width=0, layer="below")
    fig.add_vline(x=curve.cut, line=dict(color=theme.WARN, width=1.2, dash="dash"))
    fig.add_annotation(x=curve.cut, y=1, xref="x", yref="paper", xanchor="left", yanchor="top",
                       showarrow=False, text=texts.CHART_LIVE_MARK, font=dict(color=theme.WARN, size=10))


def add_member_cuts(fig: graph_objects.Figure, report: PortfolioReport, hidden: frozenset[str],
                    combined_cut: datetime | None) -> None:
    """A faint dashed line at each visible included strategy's own cut, when it has live."""
    for member in report.members:
        if not drawable(member) or member.excluded or str(member.variant_id) in hidden:
            continue
        if live_start(member.curve) is not None and member.cut != combined_cut:
            fig.add_vline(x=member.cut, opacity=0.35,
                          line=dict(color=theme.WARN, width=1, dash="dash"))


def style_layout(fig: graph_objects.Figure, report: PortfolioReport, mode: str) -> None:
    pct = mode == "pct"
    axis_y = dict(**EIXO, ticksuffix="%" if pct else "",
                  tickprefix="" if pct else simbolo_moeda(report.currency) + " ")
    slider = dict(visible=True, bgcolor=theme.SURFACE_2, bordercolor=theme.LINE, thickness=0.08)
    fig.update_layout(
        **{**BASE, "margin": dict(l=10, r=10, t=18, b=10)}, hovermode="x unified",
        uirevision=report.portfolio_id, xaxis=dict(**EIXO, type="date", rangeslider=slider),
        yaxis=axis_y,
    )
    base = 0.0 if pct else report.capital
    if base is not None and (pct or report.combined is not None):
        fig.add_hline(y=base, line=dict(color=theme.LINE, width=1, dash="dot"))


def empty_figure(message: str, portfolio_id: int | None = None) -> graph_objects.Figure:
    fig = graph_objects.Figure()
    fig.update_layout(**BASE, uirevision=portfolio_id, xaxis=dict(visible=False),
                      yaxis=dict(visible=False),
                      annotations=[dict(text=message, showarrow=False,
                                        font=dict(color=theme.MUTED, size=12))])
    return fig


def empty_message(report: PortfolioReport) -> str | None:
    """Why there is nothing to draw, before looking at what the legend hides."""
    if not report.members:
        return texts.CHART_EMPTY_NO_MEMBERS
    ready = [m for m in report.members if drawable(m)]
    if not ready:
        return texts.CHART_EMPTY_NO_TRADES
    if all(m.excluded for m in ready):
        return texts.CHART_EMPTY_NONE_INCLUDED
    return None


def equity_figure(report: PortfolioReport, mode: str, hidden: frozenset[str],
                  highlighted: int | None) -> graph_objects.Figure:
    """Equity curves in `mode` "pct" (Curve.pct) or "money" (Curve.money).

    `hidden` holds line keys switched off by the legend: str(variant_id) or COMBINED_KEY.
    `highlighted` is the variant id of the picked card; the other members fade.
    """
    if mode not in MODES:
        raise ValueError(f"unknown chart mode: {mode!r}")
    message = empty_message(report)
    if message is not None:
        return empty_figure(message, report.portfolio_id)
    traces = member_traces(report, mode, hidden, highlighted)
    traces += combined_traces(report, mode, hidden, highlighted)
    if not traces:
        return empty_figure(texts.CHART_EMPTY_ALL_HIDDEN, report.portfolio_id)
    fig = graph_objects.Figure(traces)
    style_layout(fig, report, mode)
    combined = combined_curve(report)
    has_band = combined is not None and live_start(combined) is not None
    add_member_cuts(fig, report, hidden, combined.cut if has_band else None)
    if has_band:
        add_live_band(fig, combined)
    return fig

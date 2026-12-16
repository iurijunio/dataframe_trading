"""The sparkline of a card: a static SVG image, light enough for one per strategy.

Same drawing as mockup 3c (`spark`): history thin and faded, the live part in full colour
over a yellow band that starts at the cut, a black dot on the cut. Every card shares one
time axis, so the cuts of two strategies line up the way they do on the big chart.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from dash import html

from core.portfolio.analysis.curves import Curve
from core.portfolio.analysis.report import PortfolioReport
from ui import theme
from ui.portfolio.figures import live_start

WIDTH, HEIGHT = 380, 112  # the mockup's viewBox; CSS stretches it to the card width
MAX_POINTS = 240  # more points than pixels only weighs the page
EXCLUDED_STROKE = "#6b6b73"
BAND = "rgba(255,201,60,.08)"


@dataclass(frozen=True)
class TimeSpan:
    start: datetime
    end: datetime


@dataclass(frozen=True)
class SparkLook:
    color: str  # live part and cut dot
    history_color: str
    excluded: bool = False


def span_of(report: PortfolioReport) -> TimeSpan | None:
    """The time axis shared by every sparkline: from the first to the last point drawn."""
    curves = [m.curve for m in report.members if m.curve and m.curve.ts]
    if report.combined and report.combined.curve and report.combined.curve.ts:
        curves.append(report.combined.curve)
    if not curves:
        return None
    return TimeSpan(min(c.ts[0] for c in curves), max(c.ts[-1] for c in curves))


def thin(indexes: range) -> list[int]:
    """At most MAX_POINTS indexes, always keeping the first and the last."""
    step = max(1, len(indexes) // MAX_POINTS)
    kept = list(indexes[::step])
    if kept[-1] != indexes[-1]:
        kept.append(indexes[-1])
    return kept


def scaler(curve: Curve, span: TimeSpan):
    lo, hi = min(curve.money), max(curve.money)
    seconds = (span.end - span.start).total_seconds() or 1.0

    def point(i: int) -> tuple[float, float]:
        x = 2 + (curve.ts[i] - span.start).total_seconds() / seconds * (WIDTH - 4)
        y = HEIGHT - 8 - (curve.money[i] - lo) / ((hi - lo) or 1) * (HEIGHT - 16)
        return x, y

    return point


def path(point, indexes: range, attrs: str) -> str:
    d = "".join(("L" if n else "M") + "{:.1f},{:.1f}".format(*point(i)) for n, i in enumerate(thin(indexes)))
    return f'<path d="{d}" fill="none" vector-effect="non-scaling-stroke" {attrs}/>'


def live_parts(curve: Curve, point, look: SparkLook, cut: int) -> str:
    x0, y0 = point(cut)
    band = f'<rect x="{x0:.1f}" y="0" width="{WIDTH - x0:.1f}" height="{HEIGHT}" fill="{BAND}"/>'
    line = (f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="0" y2="{HEIGHT}" stroke="{theme.WARN}" '
            'stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>')
    live = path(point, range(cut, len(curve.ts)), f'stroke="{look.color}" stroke-width="1.2"')
    dot = (f'<circle cx="{x0:.1f}" cy="{y0:.1f}" r="3" fill="#000" stroke="{look.color}" '
           'stroke-width="1.4"/>')
    return band + line, live + dot


def drawing(curve: Curve | None, span: TimeSpan | None, look: SparkLook) -> str:
    if curve is None or not curve.ts or span is None:
        return ""
    point, everything = scaler(curve, span), range(len(curve.ts))
    if look.excluded:
        attrs = f'stroke="{EXCLUDED_STROKE}" stroke-dasharray="3 3" stroke-width="1"'
        return path(point, everything, attrs)
    cut = live_start(curve)
    history_attrs = f'stroke="{look.history_color}" stroke-opacity=".5" stroke-width="1"'
    if cut is None:
        return path(point, everything, history_attrs)
    under, over = live_parts(curve, point, look, cut)
    return under + path(point, range(cut + 1), history_attrs) + over


def spark_src(curve: Curve | None, span: TimeSpan | None, look: SparkLook) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
           f'preserveAspectRatio="none">{drawing(curve, span, look)}</svg>')
    return "data:image/svg+xml;utf8," + quote(svg)


def spark_image(src: str, classes: str = "") -> html.Img:
    return html.Img(src=src, className=f"pv2-spark {classes}".strip(), alt="", **{"aria-hidden": "true"})


def sparkline(curve: Curve | None, span: TimeSpan | None, look: SparkLook) -> html.Img:
    return spark_image(spark_src(curve, span, look))

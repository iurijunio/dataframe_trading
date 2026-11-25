"""Legend chips of the equity chart: one per drawn line, with an eye that hides or shows it.

`render(report, hidden)` returns the children of `ids.LEGEND`. Every chip, the combined
one included, has the pattern id `ids.legend_chip(line_key)` with the same keys as
`figures.equity_figure` (`str(variant_id)` or `COMBINED_KEY`), so one callback serves all.
"""

from __future__ import annotations

from dash import html

from core.portfolio.analysis.contracts import MemberState
from core.portfolio.analysis.report import MemberReport, PortfolioReport
from ui.portfolio import ids, texts
from ui.portfolio.figures import COMBINED_KEY
from ui.portfolio.icons import icon
from ui.portfolio.palette import member_color


def chip(key: str, name: str, swatch: html.I, shown: bool, classes: str = "") -> html.Button:
    title = (texts.HIDE_LINE if shown else texts.SHOW_LINE).format(name=name)
    parts = [swatch, name, icon("eye" if shown else "eyeoff", 13)]
    names = " ".join(c for c in ("pv2-chipbtn", classes, "" if shown else "pv2-off") if c)
    return html.Button(parts, id=ids.legend_chip(key), n_clicks=0, className=names, title=title,
                       **{"aria-pressed": "true" if shown else "false"})


def member_chip(m: MemberReport, position: int, hidden: frozenset[str]) -> html.Button:
    key = str(m.variant_id)
    swatch = html.I(style={"background": member_color(position)})
    return chip(key, m.name, swatch, key not in hidden, "pv2-excl" if m.excluded else "")


def combined_chip(hidden: frozenset[str]) -> html.Button:
    shown = COMBINED_KEY not in hidden
    button = chip(COMBINED_KEY, texts.COMBINED_SHORT, html.I(), shown, "pv2-comb")
    button.title = texts.HIDE_COMBINED if shown else texts.SHOW_COMBINED
    return button


def render(report: PortfolioReport | None, hidden: frozenset[str]) -> list:
    if report is None:
        return []
    chips = [member_chip(m, i, hidden) for i, m in enumerate(report.members)
             if m.state == MemberState.OK and m.curve and m.curve.ts]
    if report.combined and report.combined.curve and report.combined.curve.ts:
        chips.append(combined_chip(hidden))
    return chips

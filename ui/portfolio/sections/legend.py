"""Legend chips of the equity chart: one per drawn line, with an eye that hides or shows it.

`render(report, hidden)` returns the children of `ids.LEGEND`. Every chip, the combined
one included, has the pattern id `ids.legend_chip(line_key)` with the same keys as
`figures.equity_figure` (`str(variant_id)` or `COMBINED_KEY`), so one callback serves all.

Chips are drawn once per load. The eye only flips `aria-pressed` and `title` in the browser
(`ui/assets/portfolio_v2.js`), which takes both titles from the chip's `data-title-shown` /
`data-title-hidden`; the CSS shows the matching eye icon. An exclusion flips `pv2-excl` in
`className`, also in the browser.
"""

from __future__ import annotations

from dash import html

from core.portfolio.analysis.contracts import MemberState
from core.portfolio.analysis.report import MemberReport, PortfolioReport
from ui.portfolio import ids, texts
from ui.portfolio.figures import COMBINED_KEY
from ui.portfolio.icons import icon
from ui.portfolio.palette import member_color


def chip(key: str, name: str, swatch: html.I, shown: bool, classes: str) -> html.Button:
    titles = {"data-title-shown": texts.HIDE_LINE.format(name=name),
              "data-title-hidden": texts.SHOW_LINE.format(name=name)}
    return chip_button(key, [swatch, name], shown, classes, titles)


def chip_button(key: str, parts: list, shown: bool, classes: str, titles: dict) -> html.Button:
    title = titles["data-title-shown" if shown else "data-title-hidden"]
    eyes = [icon("eye", 13), icon("eyeoff", 13)]
    return html.Button([*parts, *eyes], id=ids.legend_chip(key), n_clicks=0, className=classes, title=title,
                       **{"aria-pressed": "true" if shown else "false"}, **titles)


def member_class(m: MemberReport) -> str:
    return "pv2-chipbtn" + (" pv2-excl" if m.excluded else "")


def member_chip(m: MemberReport, position: int, hidden: frozenset[str]) -> html.Button:
    key = str(m.variant_id)
    swatch = html.I(style={"background": member_color(position)})
    return chip(key, m.name, swatch, key not in hidden, member_class(m))


def combined_chip(hidden: frozenset[str]) -> html.Button:
    titles = {"data-title-shown": texts.HIDE_COMBINED, "data-title-hidden": texts.SHOW_COMBINED}
    parts = [html.I(), texts.COMBINED_SHORT]
    return chip_button(COMBINED_KEY, parts, COMBINED_KEY not in hidden, "pv2-chipbtn pv2-comb", titles)


def render(report: PortfolioReport | None, hidden: frozenset[str]) -> list:
    if report is None:
        return []
    chips = [member_chip(m, i, hidden) for i, m in enumerate(report.members)
             if m.state == MemberState.OK and m.curve and m.curve.ts]
    if report.combined and report.combined.curve and report.combined.curve.ts:
        chips.append(combined_chip(hidden))
    return chips

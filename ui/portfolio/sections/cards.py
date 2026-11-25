"""The cards column of Portfolio v2: restore button, the combined card, then one card per strategy.

`render(report, highlighted)` returns the children of the `ids.CARDS` column.
"""

from __future__ import annotations

from dash import html

from core.portfolio.analysis.report import CombinedReport, PortfolioReport
from ui import theme
from ui.portfolio import ids, texts
from ui.portfolio.figures import COMBINED_KEY
from ui.portfolio.icons import icon
from ui.portfolio.palette import member_color
from ui.portfolio.sections import card_parts
from ui.portfolio.sections.member_card import CardContext, member_card
from ui.portfolio.sections.metric_format import day, money
from ui.portfolio.sections.spark import SparkLook, TimeSpan, sparkline, span_of


def restore_bar(shown: bool) -> html.Div:
    """Always on the page (a callback listens to it); shown only while something is excluded."""
    button = html.Button(icon("reset", 15), id=ids.RESTORE, n_clicks=0, className="pv2-icbtn",
                         title=texts.RESTORE, **{"aria-label": texts.RESTORE})
    return html.Div(button, className="pv2-left-h", style=None if shown else {"display": "none"})


def empty(text: str) -> html.Div:
    return html.Div([icon("ban", 18), text], className="pv2-empty")


def sessions_text(count: int) -> str:
    return texts.LIVE_SESSIONS_ONE if count == 1 else texts.LIVE_SESSIONS.format(count=count)


def combined_head(simulated: bool, picked: bool) -> html.Div:
    pick = html.Button(texts.COMBINED_NAME, id=ids.card(COMBINED_KEY), n_clicks=0,
                       className="pv2-card-pick", **{"aria-pressed": "true" if picked else "false"})
    chip = card_parts.tag(texts.SIMULATED, "info", "flask") if simulated else None
    return html.Div([pick, chip], className="pv2-scard-h")


def combined_card(report: PortfolioReport, combined: CombinedReport, span: TimeSpan | None,
                  picked: bool) -> html.Article:
    capital = texts.COMBINED_SUB.format(money=money(report.capital, report.currency))
    since = [texts.LIVE_SINCE + " ", html.Span(day(combined.cut), className="pv2-n")]
    sub = html.Div([html.Span(capital, className="pv2-muted"), html.Span(since, className="pv2-muted")],
                   className="pv2-scard-sub")
    sessions = sessions_text(combined.live_sessions) if combined.cut else ""
    body = [
        combined_head(bool(report.excluded), picked), sub, html.Div(className="pv2-scard-chip"),
        sparkline(combined.curve, span, SparkLook(theme.WARN, theme.INK)),
        card_parts.mini_table((combined.history, combined.live), combined.variation, report.currency),
        html.Div(html.Span(sessions, className="pv2-muted pv2-fs"), className="pv2-scard-f"),
    ]
    classes = "pv2-scard pv2-comb" + (" pv2-sel" if picked else "")
    return html.Article(body, className=classes, style={"--c": theme.WARN}, **{"data-variant": COMBINED_KEY})


def combined_block(report: PortfolioReport, span: TimeSpan | None, highlighted: int | None) -> list:
    """The combined card, or why there is none (nothing to show without the portfolio capital)."""
    if not report.members:
        return [empty(texts.CARDS_EMPTY_NO_MEMBERS)]
    combined = report.combined
    if combined is None:
        return []
    if combined.cut is None:
        return [empty(texts.NONE_INCLUDED)]
    return [combined_card(report, combined, span, highlighted is None)]


def render(report: PortfolioReport | None, highlighted: int | None = None) -> list:
    if report is None:
        return [restore_bar(False)]
    span = span_of(report)
    ctx = CardContext(report.currency, span, report.warnings, highlighted)
    head = [restore_bar(bool(report.excluded))]
    members = [member_card(m, member_color(i), ctx) for i, m in enumerate(report.members)]
    return head + combined_block(report, span, highlighted) + members

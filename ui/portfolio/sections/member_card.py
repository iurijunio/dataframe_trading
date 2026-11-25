"""One strategy card of the Portfolio v2 cards column (mockup 3c `cardHtml` / `offCardHtml`)."""

from __future__ import annotations

from dataclasses import dataclass

from dash import html

from core.portfolio.analysis.contracts import LiveStatus, MemberState, Notice
from core.portfolio.analysis.report import MemberReport
from ui.portfolio import ids, texts
from ui.portfolio.palette import OFF_COLOR
from ui.portfolio.sections import card_parts
from ui.portfolio.sections.metric_format import MISSING, day, money
from ui.portfolio.sections.spark import SparkLook, TimeSpan, sparkline


@dataclass(frozen=True)
class CardContext:
    """What every card of one report shares."""

    currency: str
    span: TimeSpan | None
    warnings: tuple[Notice, ...]
    highlighted: int | None = None


def article(children: list, classes: str, color: str, variant_id: int) -> html.Article:
    return html.Article(children, className=f"pv2-scard {classes}".strip(), style={"--c": color},
                        **{"data-variant": str(variant_id)})


def sub_line(m: MemberReport, currency: str) -> html.Div:
    who = texts.MEMBER_SUB.format(timeframe=m.timeframe or MISSING, money=money(m.capital, currency))
    since = html.Span([texts.LIVE_SINCE + " ", html.Span(day(m.cut), className="pv2-n")],
                      className="pv2-muted")
    return html.Div([html.Span(who, className="pv2-muted"), since], className="pv2-scard-sub")


def pick_button(m: MemberReport, picked: bool) -> html.Button:
    return html.Button(m.name, id=ids.card(m.variant_id), n_clicks=0, className="pv2-card-pick",
                       **{"aria-pressed": "true" if picked else "false"})


def chip_area(m: MemberReport, warnings: tuple[Notice, ...]) -> html.Div:
    """Excluded beats everything; then the live state (failed warning, pending loading)."""
    chip = None
    if m.excluded:
        chip = card_parts.tag(texts.EXCLUDED, "neutral", "ban")
    elif m.live_status == LiveStatus.FAILED:
        tip = card_parts.failed_notice(m.name, warnings)
        chip = card_parts.tag(texts.LIVE_STATUS[LiveStatus.FAILED], "warn", "alert", tip)
    elif m.live_status == LiveStatus.PENDING:
        chip = card_parts.loading(texts.LIVE_STATUS[LiveStatus.PENDING])
    return html.Div(chip, className="pv2-scard-chip")


def ok_card(m: MemberReport, color: str, ctx: CardContext) -> html.Article:
    picked = ctx.highlighted == m.variant_id
    head = html.Div([pick_button(m, picked), card_parts.include_switch(m.variant_id, m.name, not m.excluded)],
                    className="pv2-scard-h")
    foot = html.Div([*card_parts.plan_tags(m.recorded_anyway, m.pending), html.Span(className="pv2-spacer"),
                     card_parts.remove_button(m.variant_id, m.name)], className="pv2-scard-f")
    body = [
        head, sub_line(m, ctx.currency), chip_area(m, ctx.warnings),
        sparkline(m.curve, ctx.span, SparkLook(color, color, m.excluded)),
        card_parts.mini_table((m.history, m.live), m.variation, ctx.currency), foot,
    ]
    classes = ("pv2-sel" if picked else "") + (" pv2-excl" if m.excluded else "")
    return article(body, classes, color, m.variant_id)


def off_card(m: MemberReport, ctx: CardContext) -> html.Article:
    """A strategy outside the numbers: no plan, a plan without capital, or no walk-forward trades."""
    state = card_parts.tag(texts.MEMBER_STATE[m.state], "neutral", tip=texts.MEMBER_STATE_TIPS[m.state])
    head = html.Div([html.B(m.name), state], className="pv2-scard-h")
    foot = html.Div([html.Span(className="pv2-spacer"), card_parts.remove_button(m.variant_id, m.name)],
                    className="pv2-scard-f")
    return article([head, sub_line(m, ctx.currency), foot], "pv2-off", OFF_COLOR, m.variant_id)


def member_card(m: MemberReport, color: str, ctx: CardContext) -> html.Article:
    return ok_card(m, color, ctx) if m.state == MemberState.OK else off_card(m, ctx)

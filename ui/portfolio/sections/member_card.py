"""One strategy card of the Portfolio v2 cards column (mockup 3c `cardHtml` / `offCardHtml`).

A card is drawn once per load, with both looks of its chip area and sparkline (included and
excluded); the CSS shows the one that matches the card's `pv2-excl` class. Switching it off then
only flips that class, in the browser (`ui/assets/portfolio_v2.js`), on the id `ids.card_box`:
any redraw of a card's children costs about a second in this app.
"""

from __future__ import annotations

from dataclasses import dataclass

from dash import html

from core.portfolio.analysis.contracts import LiveStatus, MemberState, Notice
from core.portfolio.analysis.report import MemberReport
from ui.portfolio import ids, texts
from ui.portfolio.palette import OFF_COLOR
from ui.portfolio.sections import card_parts
from ui.portfolio.sections.metric_format import MISSING, day, money
from ui.portfolio.sections.spark import SparkLook, TimeSpan, spark_image, spark_src


WHEN_INCLUDED = "pv2-if-in"  # shown while the card is included
WHEN_EXCLUDED = "pv2-if-out"  # shown while the card has `pv2-excl`


@dataclass(frozen=True)
class CardContext:
    """What every card of one report shares."""

    currency: str
    span: TimeSpan | None
    warnings: tuple[Notice, ...]
    highlighted: int | None = None


def article(children: list, classes: str, color: str, variant_id: int, box_id: dict | None = None
            ) -> html.Article:
    extra = {"id": box_id} if box_id is not None else {}
    return html.Article(children, className=classes, style={"--c": color},
                        **{"data-variant": str(variant_id)}, **extra)


def card_classes(m: MemberReport, picked: bool) -> str:
    return "pv2-scard" + (" pv2-sel" if picked else "") + (" pv2-excl" if m.excluded else "")


def sub_line(m: MemberReport, currency: str) -> html.Div:
    who = texts.MEMBER_SUB.format(timeframe=m.timeframe or MISSING, money=money(m.capital, currency))
    since = html.Span([texts.LIVE_SINCE + " ", html.Span(day(m.cut), className="pv2-n")],
                      className="pv2-muted")
    return html.Div([html.Span(who, className="pv2-muted"), since], className="pv2-scard-sub")


def pick_button(name: str, picked: bool) -> html.Button:
    """The card name; the whole card picks (ui/assets/portfolio_v2.js), this keeps it reachable by Tab."""
    return html.Button(name, type="button", className="pv2-card-pick",
                       **{"aria-pressed": "true" if picked else "false"})


def live_chip(m: MemberReport, warnings: tuple[Notice, ...]):
    """The live state: failed warning, pending loading, or nothing."""
    if m.live_status == LiveStatus.FAILED:
        tip = card_parts.failed_notice(m.name, warnings)
        return card_parts.tag(texts.LIVE_STATUS[LiveStatus.FAILED], "warn", "alert", tip)
    if m.live_status == LiveStatus.PENDING:
        return card_parts.loading(texts.LIVE_STATUS[LiveStatus.PENDING])
    return None


def chip_area(m: MemberReport, warnings: tuple[Notice, ...]) -> html.Div:
    """Excluded beats the live state: the CSS shows one of the two by the card's class."""
    excluded = html.Span(card_parts.tag(texts.EXCLUDED, "neutral", "ban"), className=WHEN_EXCLUDED)
    live = html.Span(live_chip(m, warnings), className=WHEN_INCLUDED)
    return html.Div([excluded, live], className="pv2-scard-chip")


def sparks(m: MemberReport, color: str, span: TimeSpan | None) -> list[html.Img]:
    """Both sparklines, coloured and greyed; the CSS shows one by the card's class."""
    return [spark_image(spark_src(m.curve, span, SparkLook(color, color, excluded)), classes)
            for excluded, classes in ((False, WHEN_INCLUDED), (True, WHEN_EXCLUDED))]


def ok_card(m: MemberReport, color: str, ctx: CardContext) -> html.Article:
    picked = ctx.highlighted == m.variant_id
    head = html.Div([pick_button(m.name, picked),
                     card_parts.include_switch(m.variant_id, m.name, not m.excluded)], className="pv2-scard-h")
    foot = html.Div([*card_parts.plan_tags(m.recorded_anyway, m.pending), html.Span(className="pv2-spacer"),
                     card_parts.remove_button(m.variant_id, m.name)], className="pv2-scard-f")
    body = [
        head, sub_line(m, ctx.currency),
        chip_area(m, ctx.warnings), *sparks(m, color, ctx.span),
        card_parts.mini_table((m.history, m.live), m.variation, ctx.currency), foot,
    ]
    return article(body, card_classes(m, picked), color, m.variant_id, ids.card_box(m.variant_id))


def off_card(m: MemberReport, ctx: CardContext) -> html.Article:
    """A strategy outside the numbers: no plan, a plan without capital, or no walk-forward trades."""
    state = card_parts.tag(texts.MEMBER_STATE[m.state], "neutral", tip=texts.MEMBER_STATE_TIPS[m.state])
    head = html.Div([html.B(m.name), state], className="pv2-scard-h")
    foot = html.Div([html.Span(className="pv2-spacer"), card_parts.remove_button(m.variant_id, m.name)],
                    className="pv2-scard-f")
    return article([head, sub_line(m, ctx.currency), foot], "pv2-scard pv2-off", OFF_COLOR, m.variant_id)


def member_card(m: MemberReport, color: str, ctx: CardContext) -> html.Article:
    return ok_card(m, color, ctx) if m.state == MemberState.OK else off_card(m, ctx)

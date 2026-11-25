"""Small pieces shared by the cards of the Portfolio v2 screen (mockup 3c classes, `pv2-` prefix)."""

from __future__ import annotations

from dash import dcc, html

from core.portfolio.analysis.contracts import Notice, NoticeCode, Pending
from core.portfolio.analysis.performance import PeriodStats, Variation
from ui.components.cartao import dica
from ui.portfolio import ids, texts
from ui.portfolio.icons import icon
from ui.portfolio.sections.metric_format import DIRECTION, delta_chip, infinite, metric_text


def tag(text: str, kind: str, icon_name: str | None = None, tip: str | None = None) -> html.Span:
    """A rounded chip; `kind` is pos, neutral, warn, neg or info."""
    parts = [icon(icon_name, 11)] if icon_name else []
    parts.append(text)
    if tip:
        parts.append(dica(tip))
    return html.Span(parts, className=f"pv2-tag pv2-tag-{kind}")


def include_switch(variant_id: int, name: str, included: bool) -> html.Div:
    """The exclude switch: a Checklist (value [id] = included) styled as a toggle.

    Dash 4 renders an option label as text (a component there is React error #31), so the label is
    the plain accessible name; the CSS hides its text visually (`.pv2-swt .dash-options-list-option-text`).
    """
    option = {"label": texts.INCLUDE_ARIA.format(name=name), "value": variant_id}
    box = dcc.Checklist(id=ids.include_switch(variant_id), options=[option],
                        value=[variant_id] if included else [], className="pv2-swt",
                        inputClassName="pv2-swt-input")
    return html.Div(box, title=texts.INCLUDE_TITLE)


def remove_button(variant_id: int, name: str) -> html.Button:
    return html.Button(icon("trash", 14), id=ids.remove_button(variant_id), n_clicks=0,
                       className="pv2-icbtn", title=texts.REMOVE_TITLE,
                       **{"aria-label": texts.REMOVE_ARIA.format(name=name)})


def value_cell(key: str, stats: PeriodStats, currency: str, classes: str) -> html.Td:
    """A value; an infinite profit factor carries its meaning in the title (the card has no (?))."""
    title = texts.INFINITE_TIP if infinite(key, stats) else None
    return html.Td(metric_text(key, stats, currency), className=classes, title=title)


def blank_header() -> html.Th:
    return html.Th("", **{"aria-hidden": "true"})


def mini_row(key: str, columns: tuple[PeriodStats, PeriodStats], variation: Variation,
             currency: str) -> html.Tr:
    history, live = columns
    chip = delta_chip(getattr(variation, key), DIRECTION[key], arrow=True)
    return html.Tr([
        html.Th(texts.MINI_LABELS[key], scope="row"),
        value_cell(key, history, currency, "pv2-n"),
        value_cell(key, live, currency, "pv2-n pv2-live"),
        html.Td(chip),
    ])


def mini_table(columns: tuple[PeriodStats, PeriodStats], variation: Variation, currency: str
               ) -> html.Table:
    """History x live rows for profit per trade, profit factor and win rate, with the variation."""
    head = html.Thead(html.Tr([blank_header(), html.Th(texts.HISTORY), html.Th(texts.LIVE), blank_header()]))
    rows = [mini_row(key, columns, variation, currency) for key in texts.MINI_LABELS]
    return html.Table([head, html.Tbody(rows)], className="pv2-mini")


def pending_text(pending: tuple[Pending, ...]) -> str:
    items = [texts.PENDING_ITEM.format(name=p.name, reason=p.reason) for p in pending]
    return texts.PENDING_SEPARATOR.join(items) or texts.PENDING_NONE


def plan_tags(recorded_anyway: bool, pending: tuple[Pending, ...]) -> list[html.Span]:
    tags = [tag(texts.ACTIVE_PLAN, "pos", tip=texts.TIP_PLAN)]
    if recorded_anyway:
        tip = texts.TIP_RECORDED_ANYWAY.format(items=pending_text(pending))
        tags.append(tag(texts.RECORDED_ANYWAY, "warn", tip=tip))
    return tags


def failed_notice(name: str, warnings: tuple[Notice, ...]) -> str:
    """The words of this strategy's continuation-failed notice (written even when none came)."""
    for notice in warnings:
        if notice.code == NoticeCode.CONTINUATION_FAILED and notice.member == name:
            return texts.notice_text(notice.code, notice.member)
    return texts.notice_text(NoticeCode.CONTINUATION_FAILED, name)


def loading(text: str) -> html.Span:
    return html.Span([html.Span(className="pv2-spin", **{"aria-hidden": "true"}), text],
                     className="pv2-loading", role="status")

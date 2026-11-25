"""Cards drawn once per load and changed in place: ids stable, no pattern id redrawn by an exclusion.

Re-creating a component whose pattern id a callback uses costs about a second in the app, so
what an exclusion redraws (`ui/portfolio/callbacks/redraw.py`) must hold none, and a card holds
both its looks (the browser flips the card's `pv2-excl` class).
"""

from __future__ import annotations

from dash import html

from core.portfolio.analysis.report import build_report
from tests.ui_portfolio.test_sections import card_of, member, portfolio, walk
from ui.portfolio import ids
from ui.portfolio.sections.member_card import WHEN_EXCLUDED, WHEN_INCLUDED
from ui.portfolio.sections import cards


def pattern_ids(node) -> list[dict]:
    return [c.id for c in walk(node) if isinstance(getattr(c, "id", None), dict)]


def test_a_card_holds_both_looks_and_its_name_is_a_plain_button():
    children = cards.render(build_report(portfolio([member(1), member(2)])), highlighted=2)
    card = card_of(children, 2)
    assert card.id == ids.card_box(2) and card.className == "pv2-scard pv2-sel"
    assert pattern_ids(card) == [ids.card_box(2), ids.include_switch(2), ids.remove_button(2)]
    sparks = [c for c in walk(card) if isinstance(c, html.Img)]
    assert [s.className for s in sparks] == [f"pv2-spark {WHEN_INCLUDED}", f"pv2-spark {WHEN_EXCLUDED}"]
    assert "6b6b73" in sparks[1].src and "6b6b73" not in sparks[0].src  # the excluded grey
    pick = [c for c in walk(card) if isinstance(c, html.Button) and c.className == "pv2-card-pick"][0]
    assert getattr(pick, "id", None) is None and getattr(pick, "aria-pressed") == "true"


def test_an_excluded_card_only_differs_by_its_class():
    data = portfolio([member(1), member(2)])
    included = card_of(cards.render(build_report(data)), 2)
    excluded = card_of(cards.render(build_report(data, frozenset({2}))), 2)
    assert excluded.className == "pv2-scard pv2-excl" and included.className == "pv2-scard"
    switch = [c for c in walk(excluded) if getattr(c, "id", None) == ids.include_switch(2)][0]
    assert switch.value == []


def test_combined_slot_carries_the_pick_and_holds_no_pattern_id():
    data = portfolio([member(1), member(2)])
    for excluded in (frozenset(), frozenset({2})):
        report = build_report(data, excluded)
        slot = [c for c in cards.render(report) if getattr(c, "id", None) == ids.COMBINED_SLOT][0]
        assert slot.className == "pv2-comb-slot pv2-sel"
        assert pattern_ids(cards.combined_block(report, None, None)) == []
    picked = cards.render(build_report(data), highlighted=1)
    assert [c.className for c in picked if getattr(c, "id", None) == ids.COMBINED_SLOT] == ["pv2-comb-slot"]

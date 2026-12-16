"""Removing a strategy: the refused removal and the exclusions it leaves behind."""

from __future__ import annotations

from dash import no_update

from core import portfolio as registry
from tests.portfolio.conftest import banco  # noqa: F401 - shared isolated-database fixture
from tests.ui_portfolio.test_callbacks import fire, fns, open_it, two_members  # noqa: F401 - fixtures
from ui.portfolio import ids, report_cache, texts
from ui.portfolio.callbacks import members


def remove_form(pid: int, removing: int, excluded: dict) -> dict:
    return dict(portfolio_id=pid, add=None, capital="", removing=removing, excluded=excluded)


def test_removing_a_switched_off_strategy_drops_its_exclusion(fns, two_members, monkeypatch):  # noqa: F811
    pid, first, second = two_members
    open_it(fns, monkeypatch, pid)
    fire(monkeypatch, members, ids.REMOVE_CONFIRM, 1)
    stored = {str(pid): [first, second], "999": [5]}
    changed, _message, _picked, excluded = fns["change_members"]((0, 1, 0), remove_form(pid, second, stored))
    assert changed is not no_update
    assert excluded == {str(pid): [first], "999": [5]}  # other portfolios keep theirs


def test_removing_a_strategy_that_was_on_leaves_the_store_alone(fns, two_members, monkeypatch):  # noqa: F811
    pid, first, second = two_members
    open_it(fns, monkeypatch, pid)
    fire(monkeypatch, members, ids.REMOVE_CONFIRM, 1)
    stored = {str(pid): [first]}
    *_, excluded = fns["change_members"]((0, 1, 0), remove_form(pid, second, stored))
    assert excluded is no_update


def test_refused_removal_says_why_and_does_not_reload(fns, two_members, monkeypatch):  # noqa: F811
    pid, first, second = two_members
    open_it(fns, monkeypatch, pid)

    def refuse(_portfolio_id, _variant_id):
        raise ValueError("portfolio is on")

    monkeypatch.setattr(members.registry, "remover_variante", refuse)
    fire(monkeypatch, members, ids.REMOVE_CONFIRM, 1)
    stored = {str(pid): [second]}
    changed, message, picked, excluded = fns["change_members"]((0, 1, 0), remove_form(pid, second, stored))
    assert message == texts.REMOVE_BLOCKED
    assert changed is no_update and picked is no_update and excluded is no_update
    assert report_cache.CACHE.get(pid) is not None  # nothing invalidated
    assert [m["variante_id"] for m in registry.membros(pid)] == [first, second]

"""Full redraws give way to the in-place ones; in-place ones never read the database."""

from __future__ import annotations

import pytest
from dash.exceptions import PreventUpdate

from tests.portfolio.conftest import banco  # noqa: F401 - shared isolated-database fixture
from tests.ui_portfolio.test_callbacks import fire, fns, open_it, two_members, view  # noqa: F401 - fixtures
from ui.portfolio import ids, report_cache
from ui.portfolio.callbacks import select


def test_a_view_store_change_stops_the_full_redraws(fns, two_members, monkeypatch):  # noqa: F811
    # the change itself makes Dash drop an older full redraw still in flight (it would undo the change)
    pid, *_ = two_members
    opened = open_it(fns, monkeypatch, pid)
    fire(monkeypatch, select, ids.STORE_EXCLUDED, {}, props=[f"{ids.STORE_EXCLUDED}.data"])
    with pytest.raises(PreventUpdate):
        fns["render_history"](opened, view())
    with pytest.raises(PreventUpdate):
        fns["render_live"]({"portfolio_id": pid}, view(), opened)


def test_redraws_wait_for_the_reload_after_a_member_change(fns, two_members, monkeypatch):  # noqa: F811
    pid, *_ = two_members
    opened = open_it(fns, monkeypatch, pid)
    report_cache.invalidate(pid)  # what a member removal does, together with a new exclusion list

    reads = []
    monkeypatch.setattr(report_cache, "load", lambda *args, **kwargs: reads.append(args))
    with pytest.raises(PreventUpdate):
        fns["redraw_summary"]({}, opened, None)
    with pytest.raises(PreventUpdate):
        fns["redraw_figure"]({}, "pct", None, opened)
    assert reads == []  # the reload (open, live) reads; the redraws only wait for it

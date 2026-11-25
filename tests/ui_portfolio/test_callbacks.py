"""Portfolio v2 callbacks, called directly (Dash decorator unwrapped) on the isolated database."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import dash
import pytest
from dash import no_update
from dash.exceptions import PreventUpdate
from plotly import graph_objects

from core import db_manager, variantes
from core.portfolio.analysis.contracts import LiveStatus
from core import portfolio as registry
from tests.portfolio.conftest import banco  # noqa: F401 - shared isolated-database fixture
from tests.portfolio.factory import seed_active_plan, seed_member, seed_portfolio
from ui.portfolio import ids, report_cache, texts
from ui.portfolio import callbacks as portfolio_callbacks
from ui.portfolio.callbacks import chart, exclude, members, select

T0 = datetime(2023, 1, 2, 10, 0)


def daily_trades(n: int, step_days: int = 3) -> list[tuple]:
    """(entry, exit, net, contracts): n trades, one every `step_days` days, alternating gain and loss."""
    rows = []
    for i in range(n):
        entry = T0 + timedelta(days=i * step_days)
        rows.append((entry, entry + timedelta(hours=1), 120.0 if i % 3 else -80.0, 1))
    return rows


@pytest.fixture
def fns(banco, monkeypatch):  # noqa: F811 - the fixture imported above
    monkeypatch.setattr(report_cache, "CACHE", report_cache.ReportCache())
    app = dash.Dash(__name__)
    portfolio_callbacks.register(app)
    found = {}
    for cb in app.callback_map.values():
        if "callback" not in cb:
            continue  # a browser (clientside) callback has no Python function
        func = cb["callback"]
        found[func.__name__] = getattr(func, "__wrapped__", func)
    return found


@pytest.fixture
def two_members(fns):
    pid = seed_portfolio("p", 10_000.0)
    first = seed_member(pid, "alfa", 10, daily_trades(260))
    second = seed_member(pid, "beta", 11, daily_trades(200, step_days=4))
    return pid, first, second


def fire(monkeypatch, module, trigger, value=1, props=()):
    monkeypatch.setattr(module, "ctx", SimpleNamespace(
        triggered_id=trigger, triggered=[{"value": value}], triggered_prop_ids=dict.fromkeys(props)))


def text_of(component) -> str:
    plain = [c.to_plotly_json() if hasattr(c, "to_plotly_json") else c for c in component]
    return json.dumps(plain, default=lambda o: o.to_plotly_json() if hasattr(o, "to_plotly_json") else str(o),
                      ensure_ascii=False)


def view(**changes) -> dict:
    base = dict(excluded={}, hidden={}, highlighted=None, mode="pct", pick=None)
    base.update(changes)
    return base


def open_it(fns, monkeypatch, pid) -> dict:
    fire(monkeypatch, select, ids.PORTFOLIO_SELECT, pid, props=[f"{ids.PORTFOLIO_SELECT}.value"])
    opened, message = fns["open_portfolio"](pid, None)
    assert message == [] and opened["portfolio_id"] == pid
    return opened


def test_second_phase_fills_live(fns, two_members, monkeypatch):
    pid, *_ = two_members
    opened = open_it(fns, monkeypatch, pid)
    fire(monkeypatch, select, ids.STORE_OPEN, opened, props=[f"{ids.STORE_OPEN}.data"])
    cards, _kpis, _legend, _figure = fns["render_history"](opened, view())
    pending = texts.LIVE_STATUS[LiveStatus.PENDING]
    assert pending in text_of(cards)
    assert report_cache.CACHE.get(pid).with_live is False

    live, _message = fns["go_live"](opened)
    assert live["portfolio_id"] == pid and report_cache.CACHE.get(pid).with_live is True
    fire(monkeypatch, select, ids.STORE_LIVE, live, props=[f"{ids.STORE_LIVE}.data"])
    cards, *_ = fns["render_live"](live, view(), opened)
    assert pending not in text_of(cards)


def test_exclude_does_not_touch_registry(fns, two_members, monkeypatch):
    pid, first, second = two_members
    opened = open_it(fns, monkeypatch, pid)
    before = registry.membros(pid)
    switches = [ids.include_switch(first), ids.include_switch(second)]
    fire(monkeypatch, exclude, ids.include_switch(second), [])
    excluded = fns["toggle_strategy"]([[first], []], None, switches, opened, {})
    assert excluded == {str(pid): [second]}

    def no_database(*_args, **_kwargs):
        raise AssertionError("excluding must not read the database")

    monkeypatch.setattr(report_cache, "load", no_database)
    kpis_strip, combined, restore = fns["redraw_summary"](excluded, opened, None)
    assert "pv2-hide" not in restore
    figure = fns["redraw_figure"](excluded, "pct", None, opened)
    assert texts.SIMULATED in text_of(combined) and text_of(kpis_strip)
    assert any(t["meta"]["part"] == "excluded" for t in figure["data"])
    assert registry.membros(pid) == before
    with db_manager.connect(read_only=True) as con:
        assert con.execute("SELECT count(*) FROM portfolio_membros WHERE ligada").fetchone()[0] == 2


def test_restore_clears_and_a_redraw_changes_nothing(fns, two_members, monkeypatch):
    pid, first, second = two_members
    opened = open_it(fns, monkeypatch, pid)
    stored = {str(pid): [second], "999": [5]}
    switches = [ids.include_switch(first), ids.include_switch(second)]
    fire(monkeypatch, exclude, ids.include_switch(first), [first])  # switches re-created by a redraw
    with pytest.raises(PreventUpdate):
        fns["toggle_strategy"]([[first], []], None, switches, opened, stored)
    fire(monkeypatch, exclude, ids.RESTORE, 0)  # the button just appeared
    with pytest.raises(PreventUpdate):
        fns["toggle_strategy"]([[first], []], 0, switches, opened, stored)
    fire(monkeypatch, exclude, ids.RESTORE, 1)
    assert fns["toggle_strategy"]([[first], []], 1, switches, opened, stored) == {str(pid): [], "999": [5]}


def test_range_pill_sets_the_period_and_resets_the_pills(fns, two_members, monkeypatch):
    pid, *_ = two_members
    opened = open_it(fns, monkeypatch, pid)
    fire(monkeypatch, chart, ids.RANGE, "1y")
    pick, pills = fns["pick_range"]("1y", None, None)
    assert pick == {"key": "1y", "rev": 1} and pills is None
    figure = graph_objects.Figure(fns["redraw_figure"]({}, "pct", pick, opened))
    start, end = (datetime.fromisoformat(str(edge)) for edge in figure.layout.xaxis.range)
    assert end - start == timedelta(days=365)
    assert figure.layout.uirevision == f"{pid}:1"
    fire(monkeypatch, chart, ids.STORE_RANGE, pick)
    label = fns["zoom_label"](None, pick, opened, {})
    assert label == texts.PERIOD_SPAN.format(start=start.strftime("%d/%m/%Y"), end=end.strftime("%d/%m/%Y"))
    fire(monkeypatch, chart, ids.RANGE, None)  # the reset to None fires the callback again
    with pytest.raises(PreventUpdate):
        fns["pick_range"](None, None, pick)
    fire(monkeypatch, chart, ids.ZOOM_RESET, 1)
    again, _ = fns["pick_range"](None, 1, pick)
    assert again == {"key": "all", "rev": 2}
    figure = graph_objects.Figure(fns["redraw_figure"]({}, "pct", again, opened))
    assert figure.layout.xaxis.range is None and figure.layout.uirevision == f"{pid}:2"


def test_mixed_currency_message_names_strategies_not_variants(fns, two_members, monkeypatch):
    pid, first, second = two_members
    mes = variantes.criar("mes", "rompimento_canal")
    seed_active_plan(mes, 30, symbol="MES")
    form = dict(portfolio_id=pid, add=mes, capital="10.000,00", removing=None, excluded={})
    fire(monkeypatch, members, ids.ADD_BUTTON, 1)
    open_it(fns, monkeypatch, pid)
    changed, message, picked, _excluded = fns["change_members"]((1, None, 0), form)
    assert message == texts.MIXED_CURRENCY.format(currencies="R$ e US$")
    assert "estratégias" in message and "variante" not in message
    assert [m["variante_id"] for m in registry.membros(pid)] == [first, second]
    # nothing was saved: no reload, and the cached portfolio stays
    assert changed is no_update and picked is no_update and report_cache.CACHE.get(pid) is not None


def test_mixed_currency_text_lists_every_symbol():
    assert texts.mixed_currency(["USD", "BRL"]) == texts.MIXED_CURRENCY.format(currencies="R$ e US$")
    assert texts.mixed_currency(["BRL", "EUR", "USD"]).count(", ") == 1


def test_save_capital_reads_pt_br_and_invalidates(fns, two_members, monkeypatch):
    pid, *_ = two_members
    open_it(fns, monkeypatch, pid)
    form = dict(portfolio_id=pid, add=None, capital="R$ 25.000,50", removing=None, excluded={})
    fire(monkeypatch, members, ids.CAPITAL_SAVE, 1)
    _changed, message, _picked, _excluded = fns["change_members"]((0, None, 1), form)
    assert message == [] and report_cache.CACHE.get(pid) is None  # saved silently
    row = next(r for r in registry.listar() if r["portfolio_id"] == pid)
    assert row["capital"] == 25_000.5
    open_it(fns, monkeypatch, pid)
    changed, message, _picked, _excluded = fns["change_members"]((0, None, 2), {**form, "capital": "-3"})
    assert message == texts.CAPITAL_INVALID
    assert changed is no_update and report_cache.CACHE.get(pid) is not None


def test_add_without_a_strategy_picked_saves_nothing(fns, two_members, monkeypatch):
    pid, *_ = two_members
    open_it(fns, monkeypatch, pid)
    fire(monkeypatch, members, ids.ADD_BUTTON, 1)
    form = dict(portfolio_id=pid, add=None, capital="", removing=None, excluded={})
    changed, message, _picked, _excluded = fns["change_members"]((1, None, 0), form)
    assert changed is no_update and message == [] and report_cache.CACHE.get(pid) is not None


def test_a_drawing_failure_says_so(fns, two_members, monkeypatch):
    pid, *_ = two_members
    opened = open_it(fns, monkeypatch, pid)

    def broken(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(select, "render", broken)
    fire(monkeypatch, select, ids.STORE_LIVE, None, props=[f"{ids.STORE_LIVE}.data"])
    cards, kpis_strip, legend_chips, figure = fns["render_live"](None, view(), opened)
    assert (kpis_strip, legend_chips) == ([], [])
    assert {getattr(c, "id", None) for c in cards} == {ids.RESTORE_BAR, ids.COMBINED_SLOT}  # still there
    assert figure["layout"]["annotations"][0]["text"] == texts.DRAW_FAILED


def test_remove_asks_first_then_removes(fns, two_members, monkeypatch):
    pid, first, second = two_members
    open_it(fns, monkeypatch, pid)
    fire(monkeypatch, members, ids.remove_button(second), 0)  # a trash button that just appeared
    with pytest.raises(PreventUpdate):
        fns["ask_remove"]([0, 0], pid)
    fire(monkeypatch, members, ids.remove_button(second), 1)
    removing, shown, question = fns["ask_remove"]([0, 1], pid)
    assert (removing, shown) == (second, True) and "beta" in question
    fire(monkeypatch, members, ids.REMOVE_CONFIRM, 1)
    form = dict(portfolio_id=pid, add=None, capital="", removing=removing, excluded={})
    _changed, message, _picked, _excluded = fns["change_members"]((0, 1, 0), form)
    assert message == [] and [m["variante_id"] for m in registry.membros(pid)] == [first]


def test_create_selects_the_new_portfolio(fns, monkeypatch):
    fire(monkeypatch, members, ids.CREATE, 1)
    options, value, name, message = fns["portfolio_choices"](ids.MENU_VALUE, 1, None, "  novo ", None)
    assert [o["value"] for o in options] == [value] and name == "" and message == []
    _options, _value, _name, message = fns["portfolio_choices"](ids.MENU_VALUE, 2, None, " ", value)
    assert message == texts.NAME_REQUIRED


def test_legend_eye_only_on_real_clicks(fns, monkeypatch):
    fire(monkeypatch, chart, ids.legend_chip("combined"), 0)
    with pytest.raises(PreventUpdate):
        fns["toggle_line"]([0], {}, {"portfolio_id": 1})
    fire(monkeypatch, chart, ids.legend_chip("combined"), 1)
    hidden = fns["toggle_line"]([1], {"1": ["7"], "2": ["9"]}, {"portfolio_id": 1})
    assert hidden == {"1": ["7", "combined"], "2": ["9"]}  # per portfolio, like the exclusions


def test_topbar_follows_the_portfolio_currency(fns, monkeypatch):
    pid = seed_portfolio("usd", 5_000.0)
    vid = variantes.criar("mes", "rompimento_canal")
    seed_active_plan(vid, 40, symbol="MES")
    registry.adicionar_variante(pid, vid)
    opened = open_it(fns, monkeypatch, pid)
    capital, label, addable, modes = fns["fill_topbar"](opened)
    assert capital == "5.000,00" and "US$" in label
    assert modes[1]["label"] == "US$" and addable == []


def test_a_member_without_a_switch_keeps_its_exclusion():
    # strategy 2 has no switch on screen (its card lost its numbers): switching 1 off keeps 2 off
    assert exclude.switched([2], [[]], [ids.include_switch(1)]) == [1, 2]
    assert exclude.switched([1, 2], [[1]], [ids.include_switch(1)]) == [2]

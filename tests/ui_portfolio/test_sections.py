from datetime import datetime, timedelta

from dash import dcc, html

from core.portfolio.analysis.contracts import (
    LiveStatus,
    MemberInput,
    MemberState,
    Notice,
    NoticeCode,
    Pending,
    PortfolioInput,
    Trade,
)
from core.portfolio.analysis.report import build_report
from ui.portfolio import ids, layout, texts
from ui.portfolio.sections import cards, chart, kpis, legend, topbar
from ui.portfolio.sections.metric_format import MISSING
from ui.portfolio.sections.topbar import PortfolioChoice, StrategyChoice

T0 = datetime(2024, 1, 2, 10, 0)


def trade(hours, net):
    start = T0 + timedelta(hours=hours)
    return Trade(entry_ts=start, exit_ts=start + timedelta(hours=1), net=net, cost=0.0)


def member(vid, **changes):
    base = dict(
        variant_id=vid, name=f"m{vid}", timeframe="M5", has_active_plan=True,
        recorded_anyway=False, pending=(), history=(trade(0, 10.0), trade(2, -5.0), trade(3, 8.0)),
        live=(trade(6, 20.0), trade(8, -3.0)), live_status=LiveStatus.OK,
    )
    base.update(changes)
    return MemberInput(**base)


def portfolio(members, currency="BRL"):
    return PortfolioInput(
        portfolio_id=7, name="p", capital=5000.0, currency=currency, members=tuple(members),
        last_bar_ts=None, live_sessions_by_day=(),
    )


def five_states():
    failed = Notice(NoticeCode.CONTINUATION_FAILED, "m5")
    members = [
        member(1),
        member(2, has_active_plan=False),
        member(3, history=(), live=()),
        member(4, live=(), live_status=LiveStatus.PENDING),
        member(5, live=(), live_status=LiveStatus.FAILED, warnings=(failed,)),
    ]
    return portfolio(members)


def walk(node):
    """Every component under `node` (lists and the props that hold components included)."""
    if isinstance(node, (list, tuple)):
        for item in node:
            yield from walk(item)
        return
    if not hasattr(node, "to_plotly_json"):
        return
    yield node
    for name in ("children", "label"):
        yield from walk(getattr(node, name, None))
    for option in getattr(node, "options", None) or []:
        if isinstance(option, dict):
            yield from walk(option.get("label"))


def strings(node):
    """Every string the user can see or hear: text children, labels, titles, tips, options."""
    for comp in walk(node):
        props = comp.to_plotly_json()["props"]
        for key, value in props.items():
            if key in ("id", "className", "style", "figure", "src", "config") or key.startswith("data-v"):
                continue
            if isinstance(value, str):
                yield value
            if isinstance(value, (list, tuple)):
                yield from (v for v in value if isinstance(v, str))
        for option in props.get("options") or []:
            if isinstance(option, dict) and isinstance(option.get("label"), str):
                yield option["label"]


def card_of(children, vid):
    found = [c for c in walk(children) if getattr(c, "data-variant", None) == str(vid)]
    assert len(found) == 1, vid
    return found[0]


def has_class(node, name):
    return any(name in (getattr(c, "className", "") or "").split() for c in walk(node))


def text_of(node):
    return " ".join(strings(node))


def with_id(node, wanted):
    return [c for c in walk(node) if getattr(c, "id", None) == wanted]


def test_cards_render_states():
    children = cards.render(build_report(five_states()))
    ok, no_plan, no_trades = card_of(children, 1), card_of(children, 2), card_of(children, 3)
    pending, failed = card_of(children, 4), card_of(children, 5)
    assert has_class(ok, "pv2-mini") and with_id(ok, ids.include_switch(1))
    assert texts.ACTIVE_PLAN in text_of(ok)
    assert texts.MEMBER_STATE[MemberState.NO_PLAN] in text_of(no_plan)
    assert not with_id(no_plan, ids.include_switch(2)) and with_id(no_plan, ids.remove_button(2))
    assert "sem trades no walk-forward" in text_of(no_trades) and not has_class(no_trades, "pv2-mini")
    assert texts.LIVE_STATUS[LiveStatus.PENDING] in text_of(pending)
    assert any(getattr(c, "role", None) == "status" for c in walk(pending))
    assert texts.LIVE_STATUS[LiveStatus.FAILED] in text_of(failed)
    assert texts.notice_text(NoticeCode.CONTINUATION_FAILED, "m5") in text_of(failed)
    assert texts.LIVE_STATUS[LiveStatus.FAILED] not in text_of(ok)


def test_no_portfolio_capital_card_has_its_state_text():
    data = portfolio([member(1)])
    report = build_report(PortfolioInput(**{**data.__dict__, "capital": None}))
    assert texts.MEMBER_STATE[MemberState.NO_CAPITAL] in text_of(card_of(cards.render(report), 1))


def test_card_shows_timeframe_and_live_since_but_no_capital():
    text = text_of(card_of(cards.render(build_report(portfolio([member(1)]))), 1))
    assert "M5" in text and texts.LIVE_SINCE in text
    assert "capital" not in text.lower() and "R$" not in text.split(texts.LIVE_SINCE)[0]


def test_kpis_show_variation_only_when_excluded():
    data = portfolio([member(1), member(2)])
    assert not has_class(kpis.render(build_report(data)), "pv2-delta")
    shown = kpis.render(build_report(data, frozenset({2})))
    assert has_class(shown, "pv2-delta")
    # 5 trades kept of the 10 of the baseline: -50%, without an arrow on a total
    trades_kpi = [k for k in shown if texts.KPI_LABELS["trades"] in text_of(k)][0]
    assert "-50%" in text_of(trades_kpi)
    assert not any("pv2-ic-up" in (c.className or "") or "pv2-ic-down" in (c.className or "")
                   for c in walk(shown))


def test_kpis_show_six_values_and_the_live_line():
    shown = kpis.render(build_report(portfolio([member(1)])))
    assert len(shown) == 6
    assert all(texts.KPI_LIVE in text_of(k) for k in shown)
    assert "+R$ 30,00" in text_of(shown[0])


def test_kpis_without_capital_shows_the_message():
    data = portfolio([member(1)])
    no_capital = PortfolioInput(**{**data.__dict__, "capital": None})
    assert texts.NO_CAPITAL in text_of(kpis.render(build_report(no_capital)))
    assert kpis.render(None) == []


def test_card_variation_uses_member_variation_with_arrows():
    children = cards.render(build_report(portfolio([member(1)])))
    ok = card_of(children, 1)
    rows = [c for c in walk(ok) if isinstance(c, html.Tr)]
    assert [r.children[0].children for r in rows[1:]] == list(texts.MINI_LABELS.values())
    assert has_class(ok, "pv2-delta") and (has_class(ok, "pv2-ic-up") or has_class(ok, "pv2-ic-down"))


def test_combined_card_first_with_simulated_chip_and_restore_only_when_excluded():
    data = portfolio([member(1), member(2)])
    plain = cards.render(build_report(data))
    # the restore bar is always first (a callback listens to it) and hidden until something is excluded
    assert texts.COMBINED_NAME in text_of(plain[1]) and texts.SIMULATED not in text_of(plain)
    assert with_id(plain[0], ids.RESTORE) and "pv2-hide" in plain[0].className
    excluded = cards.render(build_report(data, frozenset({2})))
    assert with_id(excluded[0], ids.RESTORE) and "pv2-hide" not in excluded[0].className
    assert texts.SIMULATED in text_of(excluded)
    assert with_id(cards.render(None), ids.RESTORE)
    off = card_of(excluded, 2)
    assert texts.EXCLUDED in text_of(off) and has_class(off, "pv2-excl")
    switch = with_id(off, ids.include_switch(2))[0]
    assert isinstance(switch, dcc.Checklist) and switch.value == []


def test_recorded_anyway_chip_lists_pending_items():
    m = member(1, recorded_anyway=True, pending=(Pending("Monte Carlo", "reprovado"),))
    shown = text_of(cards.render(build_report(portfolio([m]))))
    assert texts.RECORDED_ANYWAY in shown and "Monte Carlo (reprovado)" in shown


def test_sparkline_is_a_light_svg_image():
    report = build_report(portfolio([member(1), member(2)], currency="USD"), frozenset({2}))
    children = cards.render(report)
    sparks = [c for c in walk(card_of(children, 1)) if isinstance(c, html.Img)]
    # both looks are drawn (the CSS shows one by the card's class): coloured, then greyed
    assert len(sparks) == 2 and all(s.src.startswith("data:image/svg+xml") for s in sparks)
    excluded = [c for c in walk(card_of(children, 2)) if isinstance(c, html.Img)][1]
    assert "stroke-dasharray" in excluded.src
    assert "US$" in text_of(children)


def test_topbar_fields():
    choices = (PortfolioChoice(7, "Principal", 4), PortfolioChoice(8, "Teste", 1))
    addable = (StrategyChoice(9, "ADX", False),)
    bar = topbar.render(choices, 7, 10000.0, "BRL", addable)
    capital = with_id(bar, ids.CAPITAL_INPUT)[0]
    assert capital.type == "text" and capital.inputMode == "numeric" and capital.value == "10.000,00"
    assert getattr(with_id(bar, ids.NEW_TOGGLE)[0], "aria-label") == texts.NEW_PORTFOLIO
    labels = [o["label"] for o in with_id(bar, ids.PORTFOLIO_SELECT)[0].options]
    assert labels == ["Principal · 4 estratégias", "Teste · 1 estratégia"]
    assert with_id(bar, ids.ADD_SELECT)[0].options[0]["label"] == "ADX (sem plano ativo)"
    assert texts.ADD_STRATEGY in text_of(bar)


def test_legend_has_one_chip_per_drawn_line():
    report = build_report(portfolio([member(1), member(2, has_active_plan=False)]))
    chips = legend.render(report, frozenset({"1"}))
    keys = [c.id["index"] for c in chips]
    assert keys == ["1", "combined"]
    # the eye shown follows aria-pressed (CSS); the browser flips it with the title from data-title-*
    assert getattr(chips[0], "aria-pressed") == "false" and chips[0].title == texts.SHOW_LINE.format(name="m1")
    assert getattr(chips[0], "data-title-shown") == texts.HIDE_LINE.format(name="m1")
    assert getattr(chips[1], "data-title-hidden") == texts.SHOW_COMBINED and chips[1].title == texts.HIDE_COMBINED


def test_panel_starts_hidden_with_every_wired_id():
    panel = layout.panel()
    assert panel.id == ids.PANEL and panel.style == {"display": "none"}
    present = {c.id for c in walk(panel) if isinstance(getattr(c, "id", None), str)}
    wanted = {ids.TOPBAR, ids.PORTFOLIO_SELECT, ids.NEW_TOGGLE, ids.NEW_FORM, ids.NEW_NAME, ids.CREATE,
              ids.CAPITAL_INPUT, ids.CAPITAL_SAVE, ids.ADD_SELECT, ids.ADD_BUTTON, ids.KPIS, ids.CARDS,
              ids.CHART_TOOLS, ids.CHART, ids.MODE, ids.RANGE, ids.ZOOM_LABEL, ids.ZOOM_RESET, ids.LEGEND,
              ids.MESSAGE, ids.REMOVE_CONFIRM, ids.STORE_HIDDEN, ids.STORE_HIGHLIGHT, ids.STORE_REMOVING}
    assert wanted <= present


def test_no_visible_variante_word():
    report = build_report(five_states(), frozenset({1}))
    choices = (PortfolioChoice(7, "Principal", 5),)
    tree = [layout.panel(), cards.render(report), kpis.render(report), legend.render(report, frozenset()),
            topbar.render(choices, 7, 5000.0, "BRL", (StrategyChoice(9, "ADX", True),)), chart.render()]
    seen = list(strings(tree))
    assert seen and not [s for s in seen if "variante" in s.lower()]


def test_no_dict_as_html_child():
    report = build_report(five_states(), frozenset({1}))
    tree = [layout.panel(), cards.render(report), kpis.render(report), legend.render(report, frozenset())]
    for comp in walk(tree):
        kids = getattr(comp, "children", None)
        kids = kids if isinstance(kids, (list, tuple)) else [kids]
        assert not [k for k in kids if isinstance(k, dict)], comp


def test_infinite_profit_factor_is_not_missing_data():
    winners = member(1, history=(trade(0, 10.0), trade(2, 5.0)), live=(trade(6, 4.0),))
    report = build_report(portfolio([winners]))
    pf_kpi = kpis.render(report)[2]
    assert texts.KPI_LABELS["profit_factor"] in text_of(pf_kpi)
    value, live_line = pf_kpi.children[1], pf_kpi.children[2]
    assert value.children == texts.INFINITE and live_line.children[-1].children == texts.INFINITE
    assert "sem perda ainda" in texts.KPI_TIPS["profit_factor"]
    pf_row = [r for r in walk(card_of(cards.render(report), 1)) if isinstance(r, html.Tr)][2]
    assert [td.children for td in pf_row.children[1:3]] == [texts.INFINITE, texts.INFINITE]
    assert pf_row.children[1].title == texts.INFINITE_TIP
    no_live = build_report(portfolio([member(1, live=())]))
    assert MISSING in text_of(kpis.render(no_live)[2])


def test_kpis_with_no_combined_trades_show_the_empty_message():
    report = build_report(portfolio([member(1), member(2)]), frozenset({1, 2}))
    shown = kpis.render(report)
    assert len(shown) == 1 and texts.NONE_INCLUDED in text_of(shown)


def test_blank_header_cells_are_hidden_from_screen_readers():
    children = cards.render(build_report(portfolio([member(1)])))
    head = [c for c in walk(children) if isinstance(c, html.Thead)][0]
    cells = head.children.children
    assert [getattr(cells[i], "aria-hidden", None) for i in (0, 3)] == ["true", "true"]

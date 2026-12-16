from datetime import datetime, timedelta

from core.portfolio.analysis.contracts import LiveStatus, MemberInput, PortfolioInput, Trade
from core.portfolio.analysis.report import build_report
from ui.portfolio import texts
from ui.portfolio.figures import COMBINED_KEY, CUT_PREFIX, equity_figure

T0 = datetime(2024, 1, 2, 10, 0)


def trade(hours, net):
    start = T0 + timedelta(hours=hours)
    return Trade(entry_ts=start, exit_ts=start + timedelta(hours=1), net=net, cost=0.0)


def member(vid, history, live=()):
    return MemberInput(
        variant_id=vid, name=f"m{vid}", timeframe="5m", has_active_plan=True,
        recorded_anyway=False, pending=(), history=tuple(history), live=tuple(live),
        live_status=LiveStatus.OK,
    )


def portfolio(members, capital=5000.0):
    return PortfolioInput(
        portfolio_id=7, name="p", capital=capital, currency="BRL", members=tuple(members),
        last_bar_ts=None, live_sessions_by_day=(),
    )


def two_members_with_live():
    # member 1 cut at hour 3 (earliest), member 2 cut at hour 6
    first = member(1, [trade(0, 10.0), trade(2, -5.0)], [trade(4, 20.0), trade(8, 3.0)])
    second = member(2, [trade(1, 7.0), trade(5, 4.0)], [trade(9, -2.0)])
    return build_report(portfolio([first, second]))


def traces_of(fig, key):
    return [t for t in fig.data if t.meta and t.meta["line"] == key]


def first_points_by_line(fig):
    firsts = {}
    for t in fig.data:
        if not t.meta:
            continue
        x0, y0 = t.x[0], t.y[0]
        key = t.meta["line"]
        if key not in firsts or x0 < firsts[key][0]:
            firsts[key] = (x0, y0)
    return firsts


def vrects(fig):
    return [s for s in fig.layout.shapes if s.type == "rect"]


def test_pct_mode_all_lines_start_at_zero():
    fig = equity_figure(two_members_with_live(), "pct")
    firsts = first_points_by_line(fig)
    assert set(firsts) == {"1", "2", COMBINED_KEY}
    assert all(y == 0.0 for _, y in firsts.values())


def test_money_mode_starts_every_line_at_the_portfolio_capital():
    fig = equity_figure(two_members_with_live(), "money")
    firsts = first_points_by_line(fig)
    assert set(firsts) == {"1", "2", COMBINED_KEY}
    assert all(y == 5000.0 for _, y in firsts.values())


def test_every_line_drawn_and_member_cuts_named_by_line():
    # the browser hides lines (ui/assets/portfolio_v2.js): the server draws them all, cuts named by key
    fig = equity_figure(two_members_with_live(), "pct")
    assert traces_of(fig, "1") and traces_of(fig, "2") and traces_of(fig, COMBINED_KEY)
    cuts = [s.name for s in fig.layout.shapes if s.name]
    assert cuts and all(name.startswith(CUT_PREFIX) for name in cuts)
    assert {name[len(CUT_PREFIX):] for name in cuts} <= {"1", "2"}
    assert fig.layout.meta["all_hidden"]["text"] == texts.CHART_EMPTY_ALL_HIDDEN


def test_band_starts_at_combined_cut():
    report = two_members_with_live()
    fig = equity_figure(report, "pct")
    (band,) = vrects(fig)
    assert band.x0 == report.combined.cut
    assert band.x1 == report.combined.curve.ts[-1]
    notes = [a for a in fig.layout.annotations if a.text.strip() == texts.CHART_LIVE_MARK.strip()]
    assert len(notes) == 1 and notes[0].x == report.combined.cut


def test_live_part_starts_at_last_point_before_cut():
    report = two_members_with_live()
    fig = equity_figure(report, "pct")
    (live,) = [t for t in traces_of(fig, "1") if t.meta["part"] == "live"]
    cut = report.members[0].cut
    assert live.x[0] == cut
    assert all(x > cut for x in live.x[1:])


def test_no_live_draws_no_band():
    report = build_report(portfolio([member(1, [trade(0, 10.0), trade(2, -5.0)])]))
    fig = equity_figure(report, "pct")
    assert vrects(fig) == []
    assert not [a for a in fig.layout.annotations if a.text.strip() == texts.CHART_LIVE_MARK.strip()]
    assert not [t for t in fig.data if t.meta and t.meta["part"] == "live"]


def test_every_trace_carries_its_look_for_the_browser():
    fig = equity_figure(two_members_with_live(), "pct")
    history, live = [t for t in traces_of(fig, "2") if t.meta["part"] in ("history", "live")]
    # the fade multiplies the history's own transparency, as in the mockup's SVG group
    assert history.meta["look"] == {"opacity": 0.45, "faded": 0.1125, "width": 1.0, "picked_width": 1.4}
    assert live.meta["look"] == {"opacity": 1.0, "faded": 0.25, "width": 1.2, "picked_width": 2.2}
    assert history.opacity == 0.45 and live.line.width == 1.2  # drawn as with no card picked
    combined = [t for t in traces_of(fig, COMBINED_KEY) if t.meta["part"] == "history"][0]
    assert combined.meta["look"]["faded"] == round(0.8 * 0.55, 4)
    assert combined.meta["look"]["picked_width"] == combined.meta["look"]["width"]


def test_zoom_survives_updates_and_range_slider_is_on():
    fig = equity_figure(two_members_with_live(), "pct")
    assert fig.layout.uirevision == 7
    assert fig.layout.xaxis.rangeslider.visible is True


def test_empty_states_show_a_message():
    no_members = equity_figure(build_report(portfolio([])), "pct")
    assert no_members.layout.annotations[0].text == texts.CHART_EMPTY_NO_MEMBERS
    all_out = equity_figure(
        build_report(portfolio([member(1, [trade(0, 1.0)])]), frozenset({1})), "pct"
    )
    assert all_out.layout.annotations[0].text == texts.CHART_EMPTY_NONE_INCLUDED


def test_excluded_member_drawn_as_one_dashed_line():
    report = build_report(portfolio([member(1, [trade(0, 1.0)], [trade(4, 2.0)]),
                                     member(2, [trade(1, 1.0)])]), frozenset({2}))
    fig = equity_figure(report, "pct")
    (line,) = traces_of(fig, "2")
    assert line.meta["part"] == "excluded" and line.line.dash == "dot"


def test_no_portfolio_capital_draws_no_line_and_says_why():
    report = build_report(portfolio([member(1, [trade(0, 1.0)], [trade(4, 2.0)])], capital=None))
    fig = equity_figure(report, "pct")
    assert list(fig.data) == [] and vrects(fig) == []
    assert fig.layout.annotations[0].text == texts.CHART_EMPTY_NO_CAPITAL

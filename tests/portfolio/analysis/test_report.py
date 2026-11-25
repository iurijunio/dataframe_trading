from datetime import date, datetime, timedelta

import pytest

from core.portfolio.analysis.contracts import (
    LiveStatus,
    MemberInput,
    MemberState,
    Notice,
    NoticeCode,
    PortfolioInput,
    Trade,
)
from core.portfolio.analysis.report import build_report

T0 = datetime(2024, 1, 2, 10, 0)


def trade(hours, net):
    start = T0 + timedelta(hours=hours)
    return Trade(entry_ts=start, exit_ts=start + timedelta(hours=1), net=net, cost=0.0)


def member(vid, history=(), live=(), capital=1000.0, plan=True, **kw):
    return MemberInput(
        variant_id=vid, name=f"m{vid}", timeframe="5m", capital=capital, has_active_plan=plan,
        recorded_anyway=False, pending=(), history=tuple(history), live=tuple(live),
        live_status=LiveStatus.OK, **kw,
    )


def portfolio(members, capital=5000.0, sessions=(), warnings=()):
    return PortfolioInput(
        portfolio_id=1, name="p", capital=capital, currency="BRL", members=tuple(members),
        last_bar_ts=None, live_sessions_by_day=tuple(sessions), warnings=tuple(warnings),
    )


def states(report):
    return {m.variant_id: m.state for m in report.members}


def test_report_member_states():
    data = portfolio([
        member(1, [trade(0, 1.0)]),
        member(2, [trade(0, 1.0)], plan=False),
        member(3, [trade(0, 1.0)], capital=None),
        member(4, []),
    ])
    assert states(build_report(data)) == {
        1: MemberState.OK, 2: MemberState.NO_PLAN, 3: MemberState.NO_CAPITAL, 4: MemberState.NO_TRADES,
    }


@pytest.mark.parametrize("capital", [0.0, -100.0])
def test_member_capital_not_positive_is_no_capital(capital):
    data = portfolio([member(1, [trade(0, 1.0)]), member(2, [trade(0, 1.0)], capital=capital)])
    report = build_report(data)
    assert states(report)[2] == MemberState.NO_CAPITAL
    assert report.members[1].curve is None
    assert report.combined.total.trades == 1


@pytest.mark.parametrize("capital", [0.0, -100.0])
def test_portfolio_capital_not_positive_gives_no_combined(capital):
    report = build_report(portfolio([member(1, [trade(0, 10.0)])], capital=capital))
    assert report.combined is None
    assert report.members[0].state == MemberState.OK


def test_member_without_wfa_trades_is_no_trades_and_out_of_combined():
    data = portfolio([member(1, [trade(0, 10.0)]), member(2, [], live=[trade(5, 99.0)])])
    report = build_report(data)
    assert states(report)[2] == MemberState.NO_TRADES
    assert report.members[1].curve is None
    assert report.combined.total.trades == 1
    assert report.combined.total.net_profit == 10.0


def test_member_history_live_and_variation():
    data = portfolio([member(1, [trade(0, 10.0), trade(2, 10.0)], [trade(10, 5.0)])])
    m = build_report(data).members[0]
    assert m.cut == T0 + timedelta(hours=3)
    assert m.history.trades == 2 and m.live.trades == 1
    assert m.variation.profit_per_trade == -50.0
    assert m.curve.cut == m.cut and len(m.curve.ts) == 4


def test_combined_interleaves_and_counts_live_sessions():
    sessions = (date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4))
    data = portfolio(
        [member(1, [trade(0, 10.0)], [trade(30, 1.0)]), member(2, [trade(5, 20.0)], [trade(40, 1.0)])],
        sessions=sessions,
    )
    c = build_report(data).combined
    assert c.cut == T0 + timedelta(hours=1)
    assert c.total.trades == 4
    assert c.history.trades == 1 and c.live.trades == 3
    assert c.live_sessions == 2
    assert c.baseline_total is None
    assert c.curve.money[0] == 5000.0


def test_all_excluded_gives_empty_combined_stats():
    data = portfolio([member(1, [trade(0, 10.0)])])
    c = build_report(data, frozenset({1})).combined
    assert c.total.trades == 0 and c.history.trades == 0 and c.live.trades == 0
    assert c.curve is None and c.cut is None and c.live_sessions == 0
    assert c.baseline_total.trades == 1


def test_no_portfolio_capital_keeps_members_and_combined_none():
    report = build_report(portfolio([member(1, [trade(0, 10.0)])], capital=None))
    assert report.combined is None
    assert len(report.members) == 1 and report.members[0].state == MemberState.OK


def test_excluding_changes_total_and_keeps_baseline():
    data = portfolio([member(1, [trade(0, 10.0)]), member(2, [trade(3, 30.0)])])
    report = build_report(data, frozenset({2}))
    assert report.combined.total.net_profit == 10.0
    assert report.combined.baseline_total.net_profit == 40.0
    assert report.excluded == frozenset({2})
    assert report.members[1].excluded is True


def test_warnings_pass_through():
    w1 = Notice(NoticeCode.CONTINUATION_FAILED, None)
    w2 = Notice(NoticeCode.CONTINUATION_FAILED, "m1")
    data = portfolio([member(1, [trade(0, 1.0)], warnings=(w2,))], warnings=(w1,))
    assert build_report(data).warnings == (w1, w2)


def test_excluding_non_ok_member_keeps_total_and_gives_baseline():
    data = portfolio([member(1, [trade(0, 10.0)]), member(2, [trade(3, 30.0)], plan=False)])
    plain = build_report(data).combined
    report = build_report(data, frozenset({2}))
    assert report.combined.total == plain.total
    assert report.combined.baseline_total == plain.total
    assert report.members[1].state == MemberState.NO_PLAN and report.members[1].excluded is True


def test_exclusion_of_a_removed_member_is_ignored():
    # a strategy switched off and then removed leaves its id behind: the report must not stay "simulado"
    data = portfolio([member(1, [trade(0, 10.0)])])
    report = build_report(data, frozenset({1, 99}))
    assert report.excluded == frozenset({1})
    stale_only = build_report(data, frozenset({99}))
    assert stale_only.excluded == frozenset()
    assert stale_only.combined.baseline_total is None
    assert stale_only.combined == build_report(data).combined

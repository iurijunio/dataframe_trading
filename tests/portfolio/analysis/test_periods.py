from datetime import datetime, timedelta

from core.portfolio.analysis.contracts import Trade
from core.portfolio.analysis.periods import combined_cut, member_cut, split

T0 = datetime(2024, 1, 2, 10, 0)


def trade(entry, exit_):
    return Trade(entry_ts=entry, exit_ts=exit_, net=1.0, cost=0.1)


def test_member_cut_is_last_exit():
    trades = (trade(T0, T0 + timedelta(hours=1)), trade(T0, T0 + timedelta(days=2)))
    assert member_cut(trades) == T0 + timedelta(days=2)


def test_member_cut_none_without_trades():
    assert member_cut(()) is None


def test_combined_cut_is_earliest():
    later = T0 + timedelta(days=5)
    assert combined_cut([later, None, T0]) == T0
    assert combined_cut([None]) is None


def test_split_uses_entry_after_cut():
    at_cut = trade(T0, T0 + timedelta(hours=1))
    after = trade(T0 + timedelta(seconds=1), T0 + timedelta(hours=1))
    history, live = split((at_cut, after), T0)
    assert history == (at_cut,)
    assert live == (after,)
    assert split((at_cut, after), None) == ((at_cut, after), ())


def test_member_cut_is_max_exit_of_unsorted_trades():
    trades = (
        trade(T0, datetime(2024, 1, 10, 11)),
        trade(T0, datetime(2024, 1, 5, 11)),
        trade(T0, datetime(2024, 1, 8, 11)),
    )
    assert member_cut(trades) == datetime(2024, 1, 10, 11)

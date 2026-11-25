from __future__ import annotations

from datetime import date, datetime

import duckdb
import pytest

from core import db_manager
from core import portfolio as registry
from core import variantes
from core.portfolio.analysis.contracts import LiveStatus, Notice, NoticeCode
from core.portfolio.data import cache, continuation
from core.portfolio.data import load as load_mod
from core.portfolio.data.load import load
from tests.portfolio import factory, stub_strategy

T = datetime
START = datetime(2026, 1, 5)
HISTORY = [(T(2025, 12, 1, 10), T(2025, 12, 1, 11), 5.0, 2, 1.0)]


def _stub_member(pid: int, name: str, wfa_id: int, symbol: str = "WIN$N",
                 history: list | None = None) -> int:
    vid = variantes.criar(name, "stub_strategy")
    factory.seed_active_plan(vid, wfa_id, symbol=symbol, strategy="stub_strategy")
    registry.adicionar_variante(pid, vid)
    factory.seed_trades(wfa_id, history or HISTORY)
    return vid


@pytest.fixture
def live_env(banco, monkeypatch):
    monkeypatch.setattr(continuation, "load_strategy", lambda name: stub_strategy)
    cache.CACHE.clear()
    factory.seed_bars("WIN$N", START, 3)
    return factory.seed_portfolio("p", 50_000.0)


def test_load_without_live_is_fast_and_pending(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)

    def boom(*args, **kwargs):
        raise AssertionError("continuation must not run")

    monkeypatch.setattr(load_mod, "continuation_trades", boom)
    data = load(live_env, with_live=False)
    (member,) = data.members
    assert member.live == () and member.live_status == LiveStatus.PENDING
    assert member.history[0].net == 2.5  # per 1 contract
    assert data.name == "p" and data.capital == 50_000.0


def test_load_with_live_fills_continuation(live_env):
    _stub_member(live_env, "a", 1)
    data = load(live_env)
    (member,) = data.members
    assert member.live_status == LiveStatus.OK and len(member.live) > 0
    assert not hasattr(member, "capital")  # the plan capital never reaches the screen
    assert data.last_bar_ts == datetime(2026, 1, 7, 16, 59)
    assert data.live_sessions_by_day == (date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7))


def test_failed_continuation_marks_only_that_member(live_env, monkeypatch):
    _stub_member(live_env, "good", 1)
    _stub_member(live_env, "bad", 2)
    real = load_mod.continuation_trades

    def flaky(data, plan, cut, today=None):
        if plan.details["wfa_id"] == 2:
            raise RuntimeError("boom")
        return real(data, plan, cut)

    monkeypatch.setattr(load_mod, "continuation_trades", flaky)
    by_name = {m.name: m for m in load(live_env).members}
    assert by_name["good"].live_status == LiveStatus.OK and len(by_name["good"].live) > 0
    assert by_name["bad"].live_status == LiveStatus.FAILED and by_name["bad"].live == ()
    assert by_name["bad"].warnings == (Notice(NoticeCode.CONTINUATION_FAILED, "bad"),)


def test_mixed_currency_raises_moeda_mista(live_env):
    _stub_member(live_env, "a", 1)
    _stub_member(live_env, "b", 2)
    with db_manager.connect_write() as con:  # the registry refuses mixing on add: flip it after
        con.execute("UPDATE wfa_runs SET symbol = 'MES' WHERE wfa_id = 2")
    with pytest.raises(registry.MoedaMista):
        load(live_env)


def test_load_uses_cache_on_second_call(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)
    real = load_mod.continuation_trades
    calls = []

    def counting(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(load_mod, "continuation_trades", counting)
    first = load(live_env)
    second = load(live_env)
    assert len(calls) == 1
    assert first.members[0].live == second.members[0].live


def test_each_member_continuation_gets_its_own_cut(live_env, monkeypatch):
    early = [(T(2025, 12, 1, 10), T(2025, 12, 1, 11), 5.0, 1)]
    late = [(T(2025, 12, 5, 10), T(2025, 12, 5, 11), 5.0, 1)]
    _stub_member(live_env, "early", 1, history=early)
    _stub_member(live_env, "late", 2, history=late)
    real = load_mod.continuation_trades
    cuts = {}

    def spy(data, plan, cut, today=None):
        cuts[plan.details["wfa_id"]] = cut
        return real(data, plan, cut)

    monkeypatch.setattr(load_mod, "continuation_trades", spy)
    load(live_env)
    assert cuts == {1: T(2025, 12, 1, 11), 2: T(2025, 12, 5, 11)}


def test_live_sessions_skip_partial_days_and_include_only_after_cut(live_env):
    history = [(T(2026, 1, 5, 10), T(2026, 1, 5, 11), 5.0, 1)]
    _stub_member(live_env, "a", 1, history=history)
    with db_manager.connect_write() as con:
        con.execute("UPDATE trading_days SET is_partial = true WHERE date = '2026-01-06'")
    data = load(live_env, with_live=False)
    assert data.live_sessions_by_day == (date(2026, 1, 7),)


def test_failed_continuation_is_not_cached(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)
    real = load_mod.continuation_trades
    state = {"fail": True}

    def flaky(*args, **kwargs):
        if state["fail"]:
            raise RuntimeError("boom")
        return real(*args, **kwargs)

    monkeypatch.setattr(load_mod, "continuation_trades", flaky)
    assert load(live_env).members[0].live_status == LiveStatus.FAILED
    assert len(cache.CACHE) == 0
    state["fail"] = False
    assert load(live_env).members[0].live_status == LiveStatus.OK


def test_todays_bars_renew_the_key_before_trading_days_catch_up(live_env):
    # the capture stores today's bars at once; the trading_days row only comes with the next
    # morning's reconciliation. Last bar, cache key and live trades follow the bars.
    _stub_member(live_env, "a", 1)
    today = date(2026, 1, 8)
    before = load(live_env, today=today)
    factory.seed_bars("WIN$N", T(2026, 1, 8), 1, trading_days=False)
    after = load(live_env, today=today)
    assert after.last_bar_ts == T(2026, 1, 8, 16, 59)
    assert after.members[0].live != before.members[0].live
    assert after.live_sessions_by_day[-1] == today
    assert today not in before.live_sessions_by_day


def test_today_already_in_trading_days_is_not_counted_twice(live_env):
    _stub_member(live_env, "a", 1)
    data = load(live_env, with_live=False, today=date(2026, 1, 7))
    assert data.live_sessions_by_day == (date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7))


def test_todays_bars_on_the_cut_day_are_not_a_live_session(live_env):
    history = [(T(2026, 1, 8, 10), T(2026, 1, 8, 11), 5.0, 1)]
    _stub_member(live_env, "a", 1, history=history)
    factory.seed_bars("WIN$N", T(2026, 1, 8), 1, trading_days=False)
    assert load(live_env, with_live=False, today=date(2026, 1, 8)).live_sessions_by_day == ()


def test_next_morning_with_no_new_bar_counts_yesterdays_open_trade(live_env):
    # 2026-01-07 16:59 is before the 17:30 close: on that day the last trade is still open and
    # dropped. Next morning, same last bar, the session has ended: that close is real
    _stub_member(live_env, "a", 1)
    running = load(live_env, today=date(2026, 1, 7))
    ended = load(live_env, today=date(2026, 1, 8))
    assert running.last_bar_ts == ended.last_bar_ts
    assert len(ended.members[0].live) == len(running.members[0].live) + 1


def _count_bar_reads(monkeypatch) -> list[str]:
    reads = []
    real = continuation.prepare_bars

    def spy(con, symbol, *args, **kwargs):
        reads.append(symbol)
        return real(con, symbol, *args, **kwargs)

    monkeypatch.setattr(continuation, "prepare_bars", spy)
    return reads


def test_bars_are_read_once_per_symbol(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)
    _stub_member(live_env, "b", 2)
    reads = _count_bar_reads(monkeypatch)
    data = load(live_env)
    assert reads == ["WIN$N"]
    assert all(m.live_status == LiveStatus.OK and m.live for m in data.members)


def test_cache_hit_for_every_member_skips_reading_bars(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)
    _stub_member(live_env, "b", 2)
    first = load(live_env)
    reads = _count_bar_reads(monkeypatch)
    second = load(live_env)
    assert reads == []
    assert [m.live for m in second.members] == [m.live for m in first.members]


def test_no_connection_is_open_while_the_engine_runs(live_env, monkeypatch):
    # the capture is a separate process writing to this database: a reader held open during
    # the slow engine run could block it mid-session
    _stub_member(live_env, "a", 1)
    opened = []
    real_connect = db_manager.connect

    def tracking(*args, **kwargs):
        con = real_connect(*args, **kwargs)
        opened.append(con)
        return con

    def still_open(con) -> bool:
        try:
            con.execute("SELECT 1")
        except duckdb.ConnectionException:
            return False
        return True

    runs = []
    real_run = continuation.run_strategy

    def run_spy(*args, **kwargs):
        runs.append([con for con in opened if still_open(con)])
        return real_run(*args, **kwargs)

    monkeypatch.setattr(db_manager, "connect", tracking)
    monkeypatch.setattr(continuation, "run_strategy", run_spy)
    load(live_env)
    assert opened and runs == [[]]

def test_failed_bar_read_marks_that_symbols_members_failed(live_env, monkeypatch):
    _stub_member(live_env, "a", 1)

    def broken(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(continuation, "prepare_bars", broken)
    (member,) = load(live_env).members
    assert member.live_status == LiveStatus.FAILED and member.live == ()
    assert member.warnings == (Notice(NoticeCode.CONTINUATION_FAILED, "a"),)
    assert len(cache.CACHE) == 0
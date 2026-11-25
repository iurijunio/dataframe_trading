from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pytest

from core import db_manager, papel, plano, variantes
from core.engine.execution import prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from core.portfolio.data import continuation
from core.portfolio.data.members import ActivePlan
from tests.portfolio import factory, stub_strategy

START = datetime(2026, 1, 5)
N_DAYS = 3
LAST_DAY = date(2026, 1, 7)  # the seeded bars' last session: "today" while it runs
BEFORE_ALL = datetime(2026, 1, 1)


def _seed(monkeypatch, symbol: str) -> dict:
    monkeypatch.setattr(continuation, "load_strategy", lambda name: stub_strategy)
    factory.seed_bars(symbol, START, N_DAYS)
    variant_id = variantes.criar("stub", "stub_strategy")
    plano_id = factory.seed_active_plan(variant_id, wfa_id=1, symbol=symbol, strategy="stub_strategy")
    return plano.detalhes(plano_id)


@pytest.fixture
def stub(banco, monkeypatch):
    return _seed(monkeypatch, "WIN$N")


@pytest.fixture
def stub_cme(banco, monkeypatch):
    return _seed(monkeypatch, "MES")


def _run(plan, cut, today=LAST_DAY):
    with db_manager.connect(read_only=True) as con:
        return continuation.continuation_trades(con, ActivePlan.from_details(plan), plan["symbol"], cut,
                                                today=today)


def _raw_run(plan):
    with db_manager.connect(read_only=True) as con:
        bars = prepare_bars(con, plan["symbol"])
    params, profile = papel.perfil_do_plano(plan)
    instrument = db_manager.load_instrument_yaml(plan["symbol"])
    res = run_strategy(bars, stub_strategy, params, profile, instrument)
    assert res.trades["exit_ts"][-1] == bars["ts"][-1]
    assert int(res.trades["reason"][-1]) in (EXIT_CLOSE_TIME, EXIT_DATA_END)
    return res


def test_continuation_keeps_only_after_cut(stub):
    every = _run(stub, BEFORE_ALL)
    assert len(every) > 2
    cut = every[1].exit_ts
    after = _run(stub, cut)
    assert after == every[2:]
    assert all(t.entry_ts > cut for t in after)


def test_continuation_runs_one_contract(stub):
    one = _run({**stub, "contratos": 1}, BEFORE_ALL)
    three = _run({**stub, "contratos": 3}, BEFORE_ALL)
    assert [t.net for t in three] == [t.net for t in one]
    assert [t.cost for t in three] == [t.cost for t in one]


def test_open_trade_at_last_bar_is_dropped(stub):
    # bars end at 16:59 today, before the 17:30 closing time: the session is still running and
    # the engine's forced close of the last trade at the last bar is not a real exit
    res = _raw_run(stub)
    last_entry = continuation.to_datetime(res.trades["entry_ts"][-1])
    trades = _run(stub, BEFORE_ALL)
    assert len(trades) == res.n_trades - 1
    assert all(t.entry_ts != last_entry for t in trades)


def test_trade_closed_at_session_end_is_kept(stub):
    # closing time 16:59 = the last bar: the session is over and that close is real
    plan = {**stub, "profile": {"fechamento": "16:59"}}
    res = _raw_run(plan)
    assert len(_run(plan, BEFORE_ALL)) == res.n_trades


def test_last_bar_of_a_past_day_is_a_real_close(stub):
    # the last bar's session is not today: it has ended, even short of the closing time
    res = _raw_run(stub)
    assert len(_run(stub, BEFORE_ALL, today=date(2026, 1, 8))) == res.n_trades


def test_cme_open_trade_mid_session_is_dropped(stub_cme):
    # closing 12:00 NY = 18:00 on the session clock (NY + 360 min); bars end at 16:59 session time,
    # so the session is still running. Compared raw, 16:59 >= "12:00" would wrongly count the trade
    plan = {**stub_cme, "profile": {"fechamento": "12:00"}}
    res = _raw_run(plan)
    assert len(_run(plan, BEFORE_ALL)) == res.n_trades - 1


def test_cme_trade_closed_at_converted_session_end_is_kept(stub_cme):
    # 10:59 NY = 16:59 on the session clock = the last bar: the session is over
    plan = {**stub_cme, "profile": {"fechamento": "10:59"}}
    res = _raw_run(plan)
    assert len(_run(plan, BEFORE_ALL)) == res.n_trades


def test_timezone_aware_cut_is_rejected(stub):
    with pytest.raises(ValueError, match="naive"):
        _run(stub, datetime(2026, 1, 1, tzinfo=timezone.utc))


LAST_BAR = np.datetime64("2026-01-07T16:59", "ns")


def _session(today, closing="17:30"):
    return continuation.SessionEnd(last_bar_ts=LAST_BAR, closing=closing, today=today)


def _fake_result(reason):
    trades = np.array([(LAST_BAR, reason)], dtype=[("exit_ts", "datetime64[ns]"), ("reason", "i8")])
    return SimpleNamespace(trades=trades)


def test_data_end_exit_after_the_session_ended_is_a_real_close():
    # paper (`papel.calcular`) calls a last-bar exit open only while the session runs, whatever
    # its reason: a data-end exit on a finished session is the trade's real close
    res = _fake_result(EXIT_DATA_END)
    assert not continuation.still_open(res, _session(today=date(2026, 1, 8))).any()
    assert continuation.still_open(res, _session(today=LAST_DAY)).all()


def test_data_end_exit_past_the_closing_time_is_a_real_close():
    res = _fake_result(EXIT_DATA_END)
    assert not continuation.still_open(res, _session(today=LAST_DAY, closing="16:59")).any()


def _spy_open_candle(monkeypatch):
    seen = []
    real = continuation.run_strategy

    def spy(*args, vela_aberta=False, **kwargs):
        seen.append(vela_aberta)
        return real(*args, vela_aberta=vela_aberta, **kwargs)

    monkeypatch.setattr(continuation, "run_strategy", spy)
    return seen


def _cut_last_bars(after: str) -> None:
    with db_manager.connect_write() as con:
        con.execute(f"DELETE FROM bars_m1 WHERE ts > TIMESTAMP '{after}'")


def test_running_session_mid_candle_runs_with_open_candle(stub, monkeypatch):
    # bars end at 16:57 today: the 16:55 M5 candle has not closed, as in live paper
    _cut_last_bars("2026-01-07 16:57")
    seen = _spy_open_candle(monkeypatch)
    _run({**stub, "profile": {"timeframe": "M5"}}, BEFORE_ALL)
    assert seen == [True]


def test_ended_session_runs_with_closed_candle(stub, monkeypatch):
    _cut_last_bars("2026-01-07 16:57")
    seen = _spy_open_candle(monkeypatch)
    _run({**stub, "profile": {"timeframe": "M5"}}, BEFORE_ALL, today=date(2026, 1, 8))
    assert seen == [False]


def test_running_session_on_a_closed_candle_runs_with_closed_candle(stub, monkeypatch):
    # 16:59 closes the 16:55 M5 candle: paper passes no open candle there either
    seen = _spy_open_candle(monkeypatch)
    _run({**stub, "profile": {"timeframe": "M5"}}, BEFORE_ALL)
    assert seen == [False]


def test_trade_entering_at_the_cut_is_history_one_bar_later_is_live(stub):
    # live is entry_ts > cut, strictly: a trade entering exactly at the cut belongs to the history
    every = _run(stub, BEFORE_ALL)
    target = every[2]
    at_cut = _run(stub, target.entry_ts)
    assert target not in at_cut
    assert at_cut == every[3:]
    one_bar_before = _run(stub, target.entry_ts - timedelta(minutes=1))
    assert one_bar_before == every[2:]

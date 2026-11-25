from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from core import db_manager, papel, plano, variantes
from core.engine.execution import prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from core.portfolio.data import continuation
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
        return continuation.continuation_trades(con, plan, plan["symbol"], cut, today=today)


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

from __future__ import annotations

from datetime import datetime

import pytest

from core import db_manager, papel, plano, variantes
from core.engine.execution import prepare_bars, run_strategy
from core.engine.kernel import EXIT_CLOSE_TIME, EXIT_DATA_END
from core.portfolio.data import continuation
from tests.portfolio import factory, stub_strategy

SYMBOL = "WIN$N"
START = datetime(2026, 1, 5)
N_DAYS = 3
BEFORE_ALL = datetime(2026, 1, 1)


@pytest.fixture
def stub(banco, monkeypatch):
    monkeypatch.setattr(continuation, "load_strategy", lambda name: stub_strategy)
    factory.seed_bars(SYMBOL, START, N_DAYS)
    variant_id = variantes.criar("stub", "stub_strategy")
    plano_id = factory.seed_active_plan(variant_id, wfa_id=1, strategy="stub_strategy")
    return plano.detalhes(plano_id)


def _run(plan, cut):
    with db_manager.connect(read_only=True) as con:
        return continuation.continuation_trades(con, plan, SYMBOL, cut)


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


def _raw_run(plan):
    with db_manager.connect(read_only=True) as con:
        bars = prepare_bars(con, SYMBOL)
    params, profile = papel.perfil_do_plano(plan)
    res = run_strategy(bars, stub_strategy, params, profile, db_manager.load_instrument_yaml(SYMBOL))
    return res, bars["ts"][-1]


def test_open_trade_at_last_bar_is_dropped(stub):
    # bars end at 16:59, before the 17:30 closing time: the session is still running and the
    # engine's forced close of the last trade at the last bar is not a real exit
    res, last_bar = _raw_run(stub)
    assert int(res.trades["reason"][-1]) in (EXIT_CLOSE_TIME, EXIT_DATA_END)
    assert res.trades["exit_ts"][-1] == last_bar
    last_entry = continuation.to_datetime(res.trades["entry_ts"][-1])

    trades = _run(stub, BEFORE_ALL)
    assert len(trades) == res.n_trades - 1
    assert all(t.entry_ts != last_entry for t in trades)


def test_trade_closed_at_session_end_is_kept(stub):
    # closing time 16:59 = the last bar: the session is over and that close is real
    plan = {**stub, "profile": {"fechamento": "16:59"}}
    res, last_bar = _raw_run(plan)
    assert res.trades["exit_ts"][-1] == last_bar
    assert len(_run(plan, BEFORE_ALL)) == res.n_trades

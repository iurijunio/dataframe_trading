from __future__ import annotations

from datetime import datetime

from core import db_manager, plano, variantes
from core import portfolio as registry
from core.portfolio.analysis.contracts import Pending
from core.portfolio.data.members import ActivePlan, member_sources, pending_items
from tests.portfolio import factory

T = datetime


def _sources(pid):
    with db_manager.connect(read_only=True) as con:
        return member_sources(pid, con)


def test_member_sources_carry_plan_and_wfa(banco):
    pid = factory.seed_portfolio("p", 50_000.0)
    vid = factory.seed_member(pid, "alpha", 10, [(T(2026, 1, 5, 10), T(2026, 1, 5, 11), 5.0, 1)])
    (member,) = _sources(pid)
    assert member.variant_id == vid
    assert member.name == "alpha"
    assert member.has_active_plan is True
    assert member.wfa_id == 10
    assert member.symbol == "WIN$N"
    assert member.plan.capital == 100_000.0
    assert member.plan.strategy == "rompimento_canal"
    assert member.plan.details["wfa_id"] == 10
    assert member.recorded_anyway is False
    assert member.pending == ()


def test_member_without_active_plan_has_no_plan(banco):
    pid = factory.seed_portfolio("p", 50_000.0)
    vid = variantes.criar("beta", "rompimento_canal")
    registry.adicionar_variante(pid, vid)
    (member,) = _sources(pid)
    assert member.has_active_plan is False
    assert member.wfa_id is None
    assert member.plan is None


def test_active_plan_resolves_timeframe_and_capital(banco):
    vid = variantes.criar("gamma", "rompimento_canal")
    plano_id = factory.seed_active_plan(vid, 11)
    details = {**plano.detalhes(plano_id), "profile": {"timeframe": "M5"}, "capital": None}
    resolved = ActivePlan.from_details(details)
    assert (resolved.plano_id, resolved.timeframe, resolved.capital) == (plano_id, "M5", None)


def test_pending_items_become_contract_values():
    raw = [{"nome": "Monte Carlo", "motivo": "reprovado"}, {"nome": "DSR", "motivo": "não medido"}]
    assert pending_items(raw) == (Pending("Monte Carlo", "reprovado"), Pending("DSR", "não medido"))
    assert pending_items(None) == ()

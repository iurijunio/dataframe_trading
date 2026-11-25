from __future__ import annotations

from datetime import datetime

from core import variantes
from core import portfolio as registry
from core.portfolio.data.members import member_sources
from tests.portfolio import factory

T = datetime


def test_member_sources_carry_plan_and_wfa(banco):
    pid = factory.seed_portfolio("p", 50_000.0)
    vid = factory.seed_member(pid, "alpha", 10, [(T(2026, 1, 5, 10), T(2026, 1, 5, 11), 5.0, 1)])
    (member,) = member_sources(pid)
    assert member.variant_id == vid
    assert member.name == "alpha"
    assert member.has_active_plan is True
    assert member.wfa_id == 10
    assert member.symbol == "WIN$N"
    assert member.plan["capital"] == 100_000.0
    assert member.recorded_anyway is False
    assert member.pending == ()


def test_member_without_active_plan_has_no_plan(banco):
    pid = factory.seed_portfolio("p", 50_000.0)
    vid = variantes.criar("beta", "rompimento_canal")
    registry.adicionar_variante(pid, vid)
    (member,) = member_sources(pid)
    assert member.has_active_plan is False
    assert member.plano_id is None
    assert member.wfa_id is None
    assert member.plan is None

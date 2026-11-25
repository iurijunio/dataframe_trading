"""Portfolio members as the analysis sees them: registry row + active plan."""

from __future__ import annotations

from dataclasses import dataclass

from core import plano, variantes
from core import portfolio as registry


@dataclass(frozen=True)
class MemberSource:
    variant_id: int
    name: str
    has_active_plan: bool
    plano_id: int | None
    wfa_id: int | None
    symbol: str | None
    plan: dict | None  # plano.detalhes(...)
    recorded_anyway: bool
    pending: tuple


def member_sources(portfolio_id: int) -> tuple[MemberSource, ...]:
    return tuple(_source(row) for row in registry.membros(portfolio_id))


def _source(row: dict) -> MemberSource:
    active = variantes.plano_ativo(row["variante_id"])
    plano_id = active["plano_id"] if active else None
    return MemberSource(
        variant_id=row["variante_id"], name=row["nome"],
        has_active_plan=active is not None, plano_id=plano_id,
        wfa_id=row["wfa_id"], symbol=row["symbol"],
        plan=plano.detalhes(plano_id) if plano_id is not None else None,
        recorded_anyway=bool(row["gravado_mesmo_assim"]),
        pending=tuple(row["pendencias"]))

"""Portfolio members as the analysis sees them: registry row + active plan."""

from __future__ import annotations

from dataclasses import dataclass

from core import db_manager as db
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
    rows = registry.membros(portfolio_id)
    with db.connect(read_only=True) as con:
        return tuple(_source(row, con) for row in rows)


def _source(row: dict, con) -> MemberSource:
    # membros() already resolved wfa_id and symbol; only the plan id is still needed
    active = variantes.plano_ativo(row["variante_id"])
    plano_id = active["plano_id"] if active else None
    return MemberSource(
        variant_id=row["variante_id"], name=row["nome"],
        has_active_plan=active is not None, plano_id=plano_id,
        wfa_id=row["wfa_id"], symbol=row["symbol"],
        plan=plano.detalhes(plano_id, con=con) if plano_id is not None else None,
        recorded_anyway=bool(row["gravado_mesmo_assim"]),
        pending=tuple(row["pendencias"]))

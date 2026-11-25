"""Portfolio members as the analysis sees them: registry row + active plan.

The only place that reads the plan dict (`plano.detalhes`) by key: everything else gets the
resolved fields of `ActivePlan`. The dict itself rides along only for `papel.perfil_do_plano`,
which is paper's own API for building the execution profile.
"""

from __future__ import annotations

from dataclasses import dataclass

from core import plano, variantes
from core import portfolio as registry

from ..analysis.contracts import Pending


@dataclass(frozen=True)
class ActivePlan:
    plano_id: int
    strategy: str
    timeframe: str | None
    capital: float | None
    details: dict  # plano.detalhes(...), for papel.perfil_do_plano only

    @classmethod
    def from_details(cls, details: dict) -> ActivePlan:
        capital = details.get("capital")
        return cls(
            plano_id=details["plano_id"], strategy=details["strategy"],
            timeframe=(details.get("profile") or {}).get("timeframe"),
            capital=float(capital) if capital is not None else None, details=details)


@dataclass(frozen=True)
class MemberSource:
    variant_id: int
    name: str
    wfa_id: int | None
    symbol: str | None
    plan: ActivePlan | None
    recorded_anyway: bool
    pending: tuple[Pending, ...]

    @property
    def has_active_plan(self) -> bool:
        return self.plan is not None


def member_sources(portfolio_id: int, con) -> tuple[MemberSource, ...]:
    """Members of the portfolio; `con` is the caller's read connection (the registry opens its own)."""
    return tuple(_source(row, con) for row in registry.membros(portfolio_id))


def pending_items(raw: list[dict] | None) -> tuple[Pending, ...]:
    """The plan's `pendencias` ({"nome", "motivo"}) as contract values."""
    return tuple(Pending(name=p["nome"], reason=p["motivo"]) for p in raw or [])


def _source(row: dict, con) -> MemberSource:
    # membros() already resolved wfa_id and symbol; only the plan id is still needed
    active = variantes.plano_ativo(row["variante_id"])
    details = plano.detalhes(active["plano_id"], con=con) if active else None
    return MemberSource(
        variant_id=row["variante_id"], name=row["nome"],
        wfa_id=row["wfa_id"], symbol=row["symbol"],
        plan=ActivePlan.from_details(details) if details else None,
        recorded_anyway=bool(row["gravado_mesmo_assim"]),
        pending=pending_items(row["pendencias"]))

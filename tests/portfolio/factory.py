"""Public seeding helpers for the portfolio tests (isolated database only)."""

from __future__ import annotations

import math
from datetime import datetime, timedelta

from core import db_manager
from core import plano, variantes
from core import portfolio as registry

SESSION_START_HOUR = 9
SESSION_END_HOUR = 17


def seed_portfolio(name: str, capital: float) -> int:
    portfolio_id = registry.criar(name)
    registry.definir_capital(portfolio_id, capital)
    return portfolio_id


def seed_active_plan(variant_id: int, wfa_id: int, symbol: str = "WIN$N",
                     strategy: str = "rompimento_canal") -> int:
    """Mining run + WFA run + active plan for a variant; returns the plan id."""
    with db_manager.connect_write() as con:
        con.execute(
            "INSERT INTO mining_runs (run_id, symbol, strategy, created_at, "
            "n_combinacoes, status, variante_id) VALUES (?,?,?,?,?,?,?)",
            [wfa_id, symbol, strategy, "2026-01-01", 10, "concluida", variant_id])
        con.execute(
            "INSERT INTO wfa_runs (wfa_id, run_id, symbol, strategy) VALUES (?,?,?,?)",
            [wfa_id, wfa_id, symbol, strategy])
    return plano.salvar(
        wfa_id=wfa_id, run_id=wfa_id, symbol=symbol, strategy=strategy,
        nome="test", params={}, profile={}, capital=100_000.0,
        contratos=1, risco_pedido_pct=1.0, risco_efetivo_pct=0.9,
        perda_referencia=300.0, de_onde="test", margem=None,
        uso_margem_pct=50.0, camada4_travada=True, disjuntor={},
        expectativa={}, reotimizacao={}, definicoes={}, regua={})


def seed_trades(wfa_id: int, trades: list[tuple]) -> None:
    """trades: (entry_ts, exit_ts, liquido, contratos[, custo[, reason]]); stored in the given order."""
    with db_manager.connect_write() as con:
        for n, (entry, exit_, liquido, contracts, *rest) in enumerate(trades):
            cost = rest[0] if rest else None
            reason = rest[1] if len(rest) > 1 else None
            con.execute(
                "INSERT INTO wfa_trades (wfa_id, n, entry_ts, exit_ts, "
                "liquido, custo, mae, contratos, reason) VALUES (?,?,?,?,?,?,?,?,?)",
                [wfa_id, n, entry, exit_, liquido, cost, 100, contracts, reason])


def seed_member(portfolio_id: int, name: str, wfa_id: int,
                trades: list[tuple]) -> int:
    """A variant with an active plan and WFA trades, added to the portfolio."""
    variant_id = variantes.criar(name, "rompimento_canal")
    seed_active_plan(variant_id, wfa_id)
    registry.adicionar_variante(portfolio_id, variant_id)
    seed_trades(wfa_id, trades)
    return variant_id


def seed_bars(symbol: str, start: datetime, n_days: int, trading_days: bool = True) -> None:
    """M1 bars (09:00-17:00 each day) plus, unless `trading_days` is False, their trading_days rows.

    Without the rows it is today's session as the capture leaves it: bars stored, the
    trading_days row only after the next morning's reconciliation.
    """
    with db_manager.connect_write() as con:
        for day in range(n_days):
            first = start.replace(hour=SESSION_START_HOUR, minute=0, second=0, microsecond=0)
            first += timedelta(days=day)
            n_bars = (SESSION_END_HOUR - SESSION_START_HOUR) * 60
            rows = [_bar_row(symbol, first + timedelta(minutes=i), day * n_bars + i)
                    for i in range(n_bars)]
            con.executemany(
                "INSERT INTO bars_m1 VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
            if not trading_days:
                continue
            last = first + timedelta(minutes=n_bars - 1)
            con.execute(
                "INSERT INTO trading_days VALUES (?,?,?,?,?,false)",
                [symbol, first.date(), first, last, n_bars])


def _bar_row(symbol: str, ts: datetime, index: int) -> tuple:
    close = 100_000 + round(500 * math.sin(index / 30))
    return (symbol, ts, close, close + 20, close - 20, close, 10, 10, 0, 1)

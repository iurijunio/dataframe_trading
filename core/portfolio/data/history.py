"""Out-of-sample walk-forward trades of a plan, valued per 1 contract."""

from __future__ import annotations

from ..analysis.contracts import Trade


def history_trades(con, wfa_id: int) -> tuple[Trade, ...]:
    """`wfa_trades` ordered by exit time; net and cost divided by the contracts traded."""
    rows = con.execute(
        "SELECT entry_ts, exit_ts, liquido, custo, contratos FROM wfa_trades "
        "WHERE wfa_id = ? ORDER BY exit_ts, n", [wfa_id]).fetchall()
    return tuple(_to_trade(*row) for row in rows)


def _to_trade(entry_ts, exit_ts, net, cost, contracts) -> Trade:
    size = max(contracts or 1, 1)
    return Trade(entry_ts=entry_ts, exit_ts=exit_ts,
                 net=float(net or 0.0) / size, cost=float(cost or 0.0) / size)

"""Out-of-sample walk-forward trades of a plan, valued per 1 contract."""

from __future__ import annotations

from core.engine.kernel import EXIT_DATA_END

from ..analysis.contracts import Trade


def history_trades(con, wfa_id: int) -> tuple[Trade, ...]:
    """`wfa_trades` ordered by exit time; net and cost divided by the contracts traded.

    Trailing trades that closed only because the WFA's data ended are left out: that close is
    fake, so the cut falls before them and the continuation produces their real version.
    """
    rows = con.execute(
        "SELECT entry_ts, exit_ts, liquido, custo, contratos, reason FROM wfa_trades "
        "WHERE wfa_id = ? ORDER BY exit_ts, n", [wfa_id]).fetchall()
    return tuple(_to_trade(*row[:5]) for row in drop_trailing_data_end(rows))


def drop_trailing_data_end(rows: list[tuple]) -> list[tuple]:
    """`rows` (reason last) without the trailing run of data-end exits."""
    end = len(rows)
    while end and rows[end - 1][-1] == EXIT_DATA_END:
        end -= 1
    return rows[:end]


def _to_trade(entry_ts, exit_ts, net, cost, contracts) -> Trade:
    size = max(contracts or 1, 1)
    return Trade(entry_ts=entry_ts, exit_ts=exit_ts,
                 net=float(net or 0.0) / size, cost=float(cost or 0.0) / size)

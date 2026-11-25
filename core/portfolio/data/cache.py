"""In-process cache of continuation trades.

The key carries the engine version and the last bar's time: a new bar or a new engine
gives a new key, so a stale run is never served. Only the newest key per plan is kept,
so the cache stays bounded by the number of plans.
"""

from __future__ import annotations

from datetime import datetime

from core import engine

from ..analysis.contracts import Trade


def cache_key(plano_id: int, last_bar_ts: datetime) -> tuple:
    # misses a re-reconciliation of past bars and code/YAML edits until restart: accepted, a new bar renews it
    return (plano_id, engine.VERSAO, last_bar_ts)


class ContinuationCache:
    def __init__(self) -> None:
        self._entries: dict[tuple, tuple[Trade, ...]] = {}

    def get(self, key: tuple) -> tuple[Trade, ...] | None:
        return self._entries.get(key)

    def put(self, key: tuple, trades: tuple[Trade, ...]) -> None:
        # drop the older keys of the same plan: they can never be asked for again
        for old in [k for k in self._entries if k[0] == key[0]]:
            del self._entries[old]
        self._entries[key] = trades

    def clear(self) -> None:
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


CACHE = ContinuationCache()

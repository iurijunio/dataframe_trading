"""In-process cache of continuation trades.

The key carries the engine version, the last bar's time and whether that bar's session is
still running: a new bar, a new engine or the session ending (next morning, same last bar,
the trade the running session held open is now closed) gives a new key, so a stale run is
never served. Only the newest key per plan is kept,
so the cache stays bounded by the number of plans. Dash serves callbacks from several
threads, so every access holds the lock.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime

from core import engine

from ..analysis.contracts import Trade


@dataclass(frozen=True)
class CacheKey:
    plano_id: int
    engine_version: str
    last_bar_ts: datetime  # last bars_m1 row of the symbol: what the continuation reads
    session_running: bool  # continuation.session_running: decides which last-bar exits are open


def cache_key(plano_id: int, last_bar_ts: datetime, session_running: bool) -> CacheKey:
    # misses a re-reconciliation of past bars and code/YAML edits until restart: accepted, a new bar renews it
    return CacheKey(plano_id, engine.VERSAO, last_bar_ts, session_running)


class ContinuationCache:
    def __init__(self) -> None:
        self._entries: dict[CacheKey, tuple[Trade, ...]] = {}
        self._lock = threading.Lock()

    def get(self, key: CacheKey) -> tuple[Trade, ...] | None:
        with self._lock:
            return self._entries.get(key)

    def put(self, key: CacheKey, trades: tuple[Trade, ...]) -> None:
        with self._lock:
            # drop the older keys of the same plan: they can never be asked for again
            for old in [k for k in self._entries if k.plano_id == key.plano_id]:
                del self._entries[old]
            self._entries[key] = trades

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


CACHE = ContinuationCache()

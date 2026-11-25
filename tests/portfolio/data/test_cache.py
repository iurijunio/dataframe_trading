from __future__ import annotations

import threading
from datetime import datetime

from core import engine
from core.portfolio.analysis.contracts import Trade
from core.portfolio.data import cache

T1 = datetime(2026, 1, 5, 16, 59)
T2 = datetime(2026, 1, 6, 9, 0)
TRADES = (Trade(entry_ts=T1, exit_ts=T2, net=10.0, cost=1.0),)


def test_cache_key_changes_with_new_bar_session_end_and_engine_version(monkeypatch):
    first = cache.cache_key(7, T1, False)
    assert first == cache.CacheKey(
        plano_id=7, engine_version=engine.VERSAO, last_bar_ts=T1, session_running=False)
    assert cache.cache_key(7, T2, False) != first
    assert cache.cache_key(7, T1, True) != first
    monkeypatch.setattr(engine, "VERSAO", "next")
    assert cache.cache_key(7, T1, False) != first


def test_cache_get_returns_what_was_put():
    store = cache.ContinuationCache()
    key = cache.cache_key(1, T1, False)
    assert store.get(key) is None
    store.put(key, TRADES)
    assert store.get(key) == TRADES


def test_cache_keeps_only_newest_key_per_plan():
    store = cache.ContinuationCache()
    store.put(cache.cache_key(1, T1, False), TRADES)
    store.put(cache.cache_key(2, T1, False), TRADES)
    store.put(cache.cache_key(1, T2, False), ())
    assert store.get(cache.cache_key(1, T1, False)) is None
    assert store.get(cache.cache_key(1, T2, False)) == ()
    assert store.get(cache.cache_key(2, T1, False)) == TRADES
    assert len(store) == 2


def test_module_cache_is_a_continuation_cache():
    assert isinstance(cache.CACHE, cache.ContinuationCache)


def test_clear_empties_the_cache():
    store = cache.ContinuationCache()
    store.put(cache.cache_key(1, T1, False), TRADES)
    store.clear()
    assert len(store) == 0


def test_concurrent_puts_keep_one_entry_per_plan():
    store = cache.ContinuationCache()

    def writer(plan):
        for minute in range(200):
            store.put(cache.cache_key(plan, datetime(2026, 1, 5, 10, minute % 60), False), TRADES)

    threads = [threading.Thread(target=writer, args=(p % 3,)) for p in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(store) == 3

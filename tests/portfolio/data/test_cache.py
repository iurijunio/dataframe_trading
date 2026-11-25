from __future__ import annotations

from datetime import datetime

from core import engine
from core.portfolio.analysis.contracts import Trade
from core.portfolio.data import cache

T1 = datetime(2026, 1, 5, 16, 59)
T2 = datetime(2026, 1, 6, 9, 0)
TRADES = (Trade(entry_ts=T1, exit_ts=T2, net=10.0, cost=1.0),)


def test_cache_key_changes_with_new_bar_and_engine_version(monkeypatch):
    first = cache.cache_key(7, T1)
    assert first == (7, engine.VERSAO, T1)
    assert cache.cache_key(7, T2) != first
    monkeypatch.setattr(engine, "VERSAO", "next")
    assert cache.cache_key(7, T1) != first


def test_cache_get_returns_what_was_put():
    store = cache.ContinuationCache()
    key = cache.cache_key(1, T1)
    assert store.get(key) is None
    store.put(key, TRADES)
    assert store.get(key) == TRADES


def test_cache_keeps_only_newest_key_per_plan():
    store = cache.ContinuationCache()
    store.put(cache.cache_key(1, T1), TRADES)
    store.put(cache.cache_key(2, T1), TRADES)
    store.put(cache.cache_key(1, T2), ())
    assert store.get(cache.cache_key(1, T1)) is None
    assert store.get(cache.cache_key(1, T2)) == ()
    assert store.get(cache.cache_key(2, T1)) == TRADES
    assert len(store) == 2


def test_module_cache_is_a_continuation_cache():
    assert isinstance(cache.CACHE, cache.ContinuationCache)


def test_clear_empties_the_cache():
    store = cache.ContinuationCache()
    store.put(cache.cache_key(1, T1), TRADES)
    store.clear()
    assert len(store) == 0

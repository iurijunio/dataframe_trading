"""The screen's cache of the last portfolio input read (no database: `load` is replaced)."""

from __future__ import annotations

from core.portfolio.analysis.contracts import PortfolioInput
from ui.portfolio import report_cache


def data(name: str) -> PortfolioInput:
    return PortfolioInput(portfolio_id=1, name=name, capital=1000.0, currency="BRL", members=(),
                          last_bar_ts=None, live_sessions_by_day=())


def test_history_never_replaces_live_of_the_same_generation():
    cache = report_cache.ReportCache()
    assert cache.put(1, data("live"), with_live=True, generation=0)
    assert not cache.put(1, data("history"), with_live=False, generation=0)
    assert cache.get(1).data.name == "live"


def test_a_load_started_before_a_change_cannot_overwrite_it():
    cache = report_cache.ReportCache()
    old_generation = cache.generation(1)
    cache.invalidate(1)
    assert cache.get(1) is None
    assert cache.put(1, data("new"), with_live=False, generation=cache.generation(1))
    assert not cache.put(1, data("old"), with_live=True, generation=old_generation)
    assert cache.get(1).data.name == "new"


def test_report_for_reads_only_once(monkeypatch):
    calls = []

    def fake_load(portfolio_id, with_live=True):
        calls.append(with_live)
        return data("p")

    monkeypatch.setattr(report_cache, "CACHE", report_cache.ReportCache())
    monkeypatch.setattr(report_cache, "load", fake_load)
    report_cache.report_for(1)
    report_cache.report_for(1, frozenset({5}))
    assert calls == [False]

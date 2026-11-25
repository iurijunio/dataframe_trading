"""In-memory copy of the last `PortfolioInput` read per portfolio, so the screen re-runs only the analysis.

Switching a strategy off, hiding a line or changing the chart mode calls `report_for`, which
runs `build_report` on the cached input: no database read. Reading happens only in `refresh`
(selecting a portfolio, or the second, live phase). Changing members or capital calls
`invalidate`, which bumps the portfolio's generation: a slow load that started before the
change can no longer overwrite the newer one when it finishes. Dash serves callbacks from
several threads, so every access holds the lock. The last reports built per portfolio are kept
too: one exclusion fires two callbacks (summary, figure) that need the same report.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

from core.portfolio.analysis.contracts import PortfolioInput
from core.portfolio.analysis.report import PortfolioReport, build_report
from core.portfolio.data.load import load


@dataclass(frozen=True)
class Entry:
    data: PortfolioInput
    with_live: bool
    generation: int


REPORTS_KEPT = 4  # reports kept per portfolio, by exclusion set, for the entry they came from


class ReportCache:
    def __init__(self) -> None:
        self._entries: dict[int, Entry] = {}
        self._generations: dict[int, int] = {}
        self._reports: dict[int, tuple[Entry, dict[frozenset[int], PortfolioReport]]] = {}
        self._builders: dict[int, threading.Lock] = {}
        self._lock = threading.Lock()

    def builder(self, portfolio_id: int) -> threading.Lock:
        """Held while a report of this portfolio is built: the other callbacks wait and reuse it."""
        with self._lock:
            return self._builders.setdefault(portfolio_id, threading.Lock())

    def report(self, portfolio_id: int, entry: Entry, excluded: frozenset[int]) -> PortfolioReport | None:
        """The report already built from this very entry (identity, not equality) with `excluded`."""
        with self._lock:
            kept = self._reports.get(portfolio_id)
            return kept[1].get(excluded) if kept and kept[0] is entry else None

    def keep(self, portfolio_id: int, entry: Entry, excluded: frozenset[int], report: PortfolioReport) -> None:
        with self._lock:
            kept = self._reports.get(portfolio_id)
            reports = kept[1] if kept and kept[0] is entry else {}
            if len(reports) >= REPORTS_KEPT:
                reports.pop(next(iter(reports)))
            reports[excluded] = report
            self._reports[portfolio_id] = (entry, reports)

    def generation(self, portfolio_id: int) -> int:
        with self._lock:
            return self._generations.get(portfolio_id, 0)

    def get(self, portfolio_id: int) -> Entry | None:
        with self._lock:
            return self._entries.get(portfolio_id)

    def put(self, portfolio_id: int, data: PortfolioInput, with_live: bool, generation: int) -> bool:
        """Keep `data` unless it is older than the cache: a stale generation, or history over live."""
        with self._lock:
            if generation < self._generations.get(portfolio_id, 0):
                return False
            current = self._entries.get(portfolio_id)
            if current and current.generation == generation and current.with_live and not with_live:
                return False
            self._entries[portfolio_id] = Entry(data, with_live, generation)
            return True

    def invalidate(self, portfolio_id: int) -> None:
        with self._lock:
            self._generations[portfolio_id] = self._generations.get(portfolio_id, 0) + 1
            self._entries.pop(portfolio_id, None)
            self._reports.pop(portfolio_id, None)


CACHE = ReportCache()


def refresh(portfolio_id: int, with_live: bool) -> Entry:
    """Read the portfolio (MoedaMista propagates) and return what the cache now holds for it."""
    generation = CACHE.generation(portfolio_id)
    data = load(portfolio_id, with_live=with_live)
    CACHE.put(portfolio_id, data, with_live, generation)
    return CACHE.get(portfolio_id) or Entry(data, with_live, generation)


def entry_for(portfolio_id: int) -> Entry:
    """The cached input, read from the database (history only) when the cache has none."""
    return CACHE.get(portfolio_id) or refresh(portfolio_id, with_live=False)


def report_for(portfolio_id: int, excluded: frozenset[int] = frozenset()) -> PortfolioReport:
    entry = entry_for(portfolio_id)
    with CACHE.builder(portfolio_id):
        report = CACHE.report(portfolio_id, entry, excluded)
        if report is None:
            report = build_report(entry.data, excluded)
            CACHE.keep(portfolio_id, entry, excluded, report)
    return report


def invalidate(portfolio_id: int) -> None:
    CACHE.invalidate(portfolio_id)

"""Callbacks of the Portfolio v2 screen; `register(app)` wires them all (called from `r_resto`)."""

from __future__ import annotations

from ui.portfolio.callbacks import chart, exclude, members, select


def register(app) -> None:
    for module in (select, members, exclude, chart):
        module.register(app)

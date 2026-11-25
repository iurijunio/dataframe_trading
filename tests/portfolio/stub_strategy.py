"""Test-only strategy: buys every `every` bars and exits `hold` bars later.

Its stop and target are far beyond the synthetic bars' range, so a trade ends only by
its exit signal or by the end of the data: what the continuation tests need.
"""

from __future__ import annotations

import numpy as np

from strategies.base import Signals, empty_like

name = "stub_strategy"
label = "Stub"

FAR_POINTS = 1_000_000

params_schema = {
    "every": {"label": "Every", "default": 100, "min": 2, "max": 10_000, "step": 1, "tipo": "int"},
    "hold": {"label": "Hold", "default": 50, "min": 1, "max": 10_000, "step": 1, "tipo": "int"},
}


def signals(bars: dict, params: dict) -> Signals:
    n = len(bars["close"])
    out = empty_like(n)
    every = int(params.get("every", params_schema["every"]["default"]))
    hold = int(params.get("hold", params_schema["hold"]["default"]))
    entries = np.arange(0, n, every)
    out["entry_long"][entries] = True
    exits = entries + hold
    out["exit_long"][exits[exits < n]] = True
    return Signals(**out, sl_points=FAR_POINTS, tp_points=FAR_POINTS)

"""Bollinger "Fechou Fora Fechou Dentro" setup.

A candle closes outside a band, the next one closes back inside, and the
platform enters at the following open (the engine's look-ahead lock). Long
on the lower band, short on the mirror (upper band).

The own exit (saida mode 3) leaves when a candle closes at or above the
CURRENT middle band (below it for shorts). The middle moves bar by bar, so
this is a signal exit, not a fixed target: that was the user's decision. The
platform target and stop still work on top of it; whichever comes first
closes the trade.

`candle_max` filters on the candle that closed outside (`i-1`), because it
carries the force against the entry. 0 turns the filter off.

Like every strategy here it knows nothing about stop, target, schedule,
cost or position size.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from . import saida as opcao_saida
from .base import Signals

name = "fechou_fora_dentro"
label = "Fechou Fora Fechou Dentro"

params_schema = {
    "periodo_bb": {"label": "Período", "default": 20,
                   "min": 2, "max": 200, "step": 1, "tipo": "int"},
    "desvios_bb": {"label": "Desvios", "default": 2.0,
                   "min": 0.5, "max": 4.0, "step": 0.1, "tipo": "float"},
    "candle_max": {"label": "Candle máx. (pontos)", "default": 0,
                   "min": 0, "max": 5000, "step": 50, "tipo": "int",
                   "dica": "Tamanho máximo do candle que fechou fora da banda, "
                           "da máxima à mínima. 0 desliga o filtro."},
    **opcao_saida.parametro(opcao_saida.PROPRIA, propria=True),
}


def bands(close: np.ndarray, period: int, deviations: float
          ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Lower, middle and upper Bollinger bands.

    Population standard deviation (ddof=0), as in MT5's Bollinger. The mean is
    not recursive, so there is no warm-up beyond the first `period - 1` bars,
    which stay NaN: that is what prevents a signal on an incomplete window.
    """
    close = np.asarray(close, dtype=np.float64)
    lower = np.full(len(close), np.nan)
    middle = np.full(len(close), np.nan)
    upper = np.full(len(close), np.nan)
    if period < 1 or len(close) < period:
        return lower, middle, upper
    windows = sliding_window_view(close, period)
    mean = windows.mean(axis=1)
    spread = deviations * windows.std(axis=1)
    middle[period - 1:] = mean
    lower[period - 1:] = mean - spread
    upper[period - 1:] = mean + spread
    return lower, middle, upper


def _previous(x: np.ndarray) -> np.ndarray:
    """Value of the previous bar; the first bar has none (NaN)."""
    out = np.full(len(x), np.nan)
    out[1:] = x[:-1]
    return out


def _outside_candle_ok(bars: dict, candle_max: int) -> np.ndarray:
    """True where the candle of the PREVIOUS bar is small enough (or no filter)."""
    n = len(bars["close"])
    if candle_max <= 0:
        return np.ones(n, dtype=bool)
    size = np.asarray(bars["high"], dtype=np.float64) - np.asarray(bars["low"], dtype=np.float64)
    return np.nan_to_num(_previous(size) <= candle_max, nan=False).astype(bool)


def signals(bars: dict, params: dict) -> Signals:
    close = np.asarray(bars["close"], dtype=np.float64)
    lower, middle, upper = bands(close, int(params["periodo_bb"]), float(params["desvios_bb"]))
    prev_close = _previous(close)
    ok = _outside_candle_ok(bars, int(params["candle_max"]))

    # comparisons with NaN are False, so warm-up bars never signal; the
    # outside test is strict (`<`): a close exactly on the band is inside
    entry_long = (prev_close < _previous(lower)) & (close >= lower) & ok
    entry_short = (prev_close > _previous(upper)) & (close <= upper) & ok

    return opcao_saida.aplicar(Signals(
        entry_long=entry_long,
        entry_short=entry_short,
        exit_long=close >= middle,
        exit_short=close <= middle,
    ), opcao_saida.modo(params, params_schema))

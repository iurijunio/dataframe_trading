"""Narrow range candle (NR4 / NR7, Toby Crabel), entered on a close beyond it.

A candle is an NR when its range (high - low) is strictly smaller than each
of the previous `nr_candles - 1` ranges; with `nr_inside` mandatory it must
also sit inside the previous candle (lower high and higher low, strict).

Crabel's rule places stop orders one tick beyond the NR. The engine only
enters at market on the next open, so this is the user's "option A": the
signal is a candle that CLOSES above the NR's high (long) or below its low
(short), up to `nr_validade` candles after the NR, and the entry is the
following open. Pending stop entries are a possible later engine feature,
only if this version shows an edge.

One NR gives at most one long and one short: a repeated close beyond the
same side is ignored, but the opposite breakout (a failed breakout) still
signals, so the exit option (opposite signal / no exit / reverse) can act on
it. A newer NR replaces the active one.

Stop (`nr_stop`): "NR end" sends the distance from the signal close to the
NR's opposite end, which overrides the menu stop. The engine measures it
from the next open, so a gap moves the price level by the gap. "Menu" sends
nothing and the menu stop applies.
"""

from __future__ import annotations

import numpy as np
from numba import njit

from . import saida as opcao_saida
from .base import Signals

name = "candle_estreito"
label = "Candle Estreito (NR)"

INSIDE_REQUIRED = 0
STOP_AT_NR = 0

params_schema = {
    "nr_candles": {"label": "Candles (NR)", "default": 7,
                   "min": 3, "max": 20, "step": 1, "tipo": "int",
                   "dica": "O candle precisa ter a menor amplitude (máxima − mínima) "
                           "destes N candles. 7 = NR7."},
    "nr_inside": {"label": "Inside bar", "default": INSIDE_REQUIRED,
                  "min": 0, "max": 1, "step": 1, "tipo": "int",
                  "opcoes": ["Obrigatório", "Opcional"],
                  "dica": "Obrigatório: o NR também precisa estar dentro do candle "
                          "anterior (máxima menor e mínima maior)."},
    "nr_validade": {"label": "Validade (candles)", "default": 3,
                    "min": 1, "max": 10, "step": 1, "tipo": "int",
                    "dica": "Quantos candles depois do NR um fechamento fora dele "
                            "ainda vale como sinal. 1 = só o candle seguinte."},
    "nr_stop": {"label": "Stop", "default": STOP_AT_NR,
                "min": 0, "max": 1, "step": 1, "tipo": "int",
                "opcoes": ["Ponta do NR", "Do menu"],
                "dica": "Ponta do NR: compra com stop na mínima do NR, venda na "
                        "máxima. Do menu: vale o stop escolhido no menu."},
    **opcao_saida.parametro(opcao_saida.CONTRARIO),
}


def aquecimento_barras(params: dict) -> int:
    """Candles behind a signal: the NR window, the candle before it (inside
    bar) and the validity after it."""
    return int(params["nr_candles"]) + int(params["nr_validade"]) + 1


@njit(cache=True)
def narrow_range(high, low, candles, inside_required):
    """True where the candle is an NR of `candles` (and inside the previous
    one when required). Ties are not narrower: the test is strict."""
    n = len(high)
    out = np.zeros(n, dtype=np.bool_)
    for j in range(max(candles - 1, 1), n):
        rng = high[j] - low[j]
        ok = True
        for k in range(j - candles + 1, j):
            if not rng < high[k] - low[k]:
                ok = False
                break
        if ok and inside_required:
            ok = high[j] < high[j - 1] and low[j] > low[j - 1]
        out[j] = ok
    return out


@njit(cache=True)
def breakouts(high, low, close, is_nr, validity):
    """(long, short, stop distance) per candle.

    The breakout is tested against the active NR before the candle itself can
    become the new active NR. The stop distance is from the signal close to
    the NR's opposite end."""
    n = len(close)
    long_ = np.zeros(n, dtype=np.bool_)
    short = np.zeros(n, dtype=np.bool_)
    dist = np.zeros(n, dtype=np.int64)
    active = -1
    used_long = used_short = False
    for i in range(n):
        if active >= 0 and i - active <= validity:
            if not used_long and close[i] > high[active]:
                long_[i] = True
                used_long = True
                dist[i] = int(round(close[i] - low[active]))
            elif not used_short and close[i] < low[active]:
                short[i] = True
                used_short = True
                dist[i] = int(round(high[active] - close[i]))
        if is_nr[i]:
            active = i
            used_long = used_short = False
    return long_, short, dist


def signals(bars: dict, params: dict) -> Signals:
    high = np.asarray(bars["high"], dtype=np.float64)
    low = np.asarray(bars["low"], dtype=np.float64)
    close = np.asarray(bars["close"], dtype=np.float64)
    is_nr = narrow_range(high, low, int(params["nr_candles"]),
                         int(params["nr_inside"]) == INSIDE_REQUIRED)
    long_, short, dist = breakouts(high, low, close, is_nr, int(params["nr_validade"]))
    sl = dist if int(params["nr_stop"]) == STOP_AT_NR else 0
    n = len(close)
    return opcao_saida.aplicar(Signals(
        entry_long=long_,
        entry_short=short,
        exit_long=np.zeros(n, dtype=np.bool_),
        exit_short=np.zeros(n, dtype=np.bool_),
        sl_points=sl,
    ), opcao_saida.modo(params, params_schema))

"""Stop and target distances per M1 bar, the arrays the kernel freezes at entry.

Every function here returns distances in points from the entry price, one per
M1 bar. The kernel reads the value of the entry bar (rule 6 of the kernel).
A NEGATIVE stop distance means "do not enter": the entry open is already
beyond the stop, which only the technical stop can produce.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

NO_ENTRY = -1


@dataclass(frozen=True)
class LevelContext:
    """What every level builder reads besides the profile: the M1 opens, the
    timeframe bars with `vela` (`vela_do_nivel`), the instrument's tick, the
    slippage in points and the `Preparado` cache (ATR per period)."""
    open_: np.ndarray
    bars_tf: dict
    vela: np.ndarray
    tick: int
    slippage: int
    cache: dict | None


def has_stop(profile) -> bool:
    """Does this profile place a stop at all? (0 = no stop, in every type.)"""
    if profile.stop_tipo == "atr":
        return (profile.stop_atr_mult or 0) > 0 and (profile.stop_atr_periodo or 0) > 0
    if profile.stop_tipo == "percentual":
        return (profile.stop_pct or 0) > 0
    if profile.stop_tipo == "tecnico":
        return (profile.stop_candles or 0) > 0
    return (profile.stop_pontos or 0) > 0


def stop_lookback(profile) -> int:
    """Timeframe candles the stop reads behind the entry: the ATR period or
    the technical stop's N candles (warm-up of paper and the random test)."""
    if profile.stop_tipo == "atr":
        return int(profile.stop_atr_periodo or 0)
    if profile.stop_tipo == "tecnico":
        return int(profile.stop_candles or 0)
    return 0


def pct_level(open_, pct, tick) -> np.ndarray:
    """Distance in points of a stop/target as a % of the entry price, per M1
    bar. The entry fills at the bar's open (the kernel adds slippage later),
    so the open is the price reference.

    Rounds AWAY from the entry: to the integer, then up to the tick. Rounding
    down would put the stop tighter than asked, which the broker's
    `protecao` never does."""
    if not pct:
        return np.zeros(len(open_), dtype=np.int64)
    bruta = np.rint(np.asarray(open_, dtype=np.float64) * float(pct) / 100.0)
    return (np.ceil(bruta / tick) * tick).astype(np.int64)


def override_level(base: np.ndarray, custom, n: int) -> np.ndarray:
    """A strategy may override the stop/target per signal (any value > 0, on
    both sides, the technical stop's "no entry" included); otherwise layer 4's
    value stands."""
    if custom is None:
        return base
    if np.isscalar(custom):
        return np.full(n, int(custom), dtype=np.int64) if custom else base
    arr = np.asarray(custom, dtype=np.int64)
    return np.where(arr > 0, arr, base)


def on_open(v):
    """A per-minute level valid at the CLOSE -> what an entry at the minute's
    open may use: the previous minute's (the `vela_do_nivel` rule, for the
    strategy's own stop/target)."""
    if v is None or np.isscalar(v):
        return v
    arr = np.asarray(v, dtype=np.int64)
    out = np.zeros_like(arr)
    out[1:] = arr[:-1]
    return out


def multiplier_target(sl: np.ndarray, ratio, tick) -> np.ndarray:
    """Target = the stop in force x ratio, per bar. Rounded to the nearest
    tick: 200 x 2.3 is 459.999... in floating point, and truncating would put
    the target on a price the WIN does not trade (1 point less per win)."""
    return (np.rint(sl * float(ratio) / tick) * tick).astype(np.int64)


def _window_extremes(bars_tf, candles: int) -> tuple[np.ndarray, np.ndarray]:
    """Lowest low and highest high of the `candles` timeframe candles ending
    at each candle (NaN while fewer than `candles` exist)."""
    m = len(bars_tf["low"])
    low = np.full(m, np.nan)
    high = np.full(m, np.nan)
    if m >= candles:
        low[candles - 1:] = sliding_window_view(bars_tf["low"], candles).min(axis=1)
        high[candles - 1:] = sliding_window_view(bars_tf["high"], candles).max(axis=1)
    return low, high


def _margin_points(rng: np.ndarray, folga_pct, tick) -> np.ndarray:
    """Folga = a share of the whole set's range, rounded AWAY from the
    entry: to the integer, then up to the tick (as `pct_level`)."""
    raw = np.rint(rng * float(folga_pct or 0) / 100.0)
    return np.ceil(raw / tick) * tick


@dataclass(frozen=True)
class TechnicalRule:
    """The technical stop as asked (`stop_candles`, `stop_folga_pct`) plus
    the instrument's tick and the slippage in points."""
    candles: int
    folga_pct: float
    tick: int
    slippage: int


def technical_stop(bars_tf, vela, open_, rule: TechnicalRule) -> tuple[np.ndarray, np.ndarray]:
    """(long, short) stop distances behind the last `candles` closed candles.

    Long: below the lowest low, minus the folga; short: above the highest
    high, plus the folga. The level sits on the tick, away from the entry.
    `vela` = `vela_do_nivel`: the candles closed before the entry minute.
    Entry open at or beyond the level, or fewer closed candles than asked:
    `NO_ENTRY`. `candles` <= 0 = no stop (0), the platform's convention."""
    n = len(open_)
    candles, tick, slippage = int(rule.candles or 0), rule.tick, rule.slippage
    if candles <= 0:
        zero = np.zeros(n, dtype=np.int64)
        return zero, zero
    low, high = _window_extremes(bars_tf, candles)
    seen = vela >= 0
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    lo[seen] = low[vela[seen]]
    hi[seen] = high[vela[seen]]
    folga = _margin_points(hi - lo, rule.folga_pct, tick)
    stop_long = np.floor((lo - folga) / tick) * tick
    stop_short = np.ceil((hi + folga) / tick) * tick
    px = np.asarray(open_, dtype=np.float64)
    ok_long = np.isfinite(stop_long) & (px > stop_long)
    ok_short = np.isfinite(stop_short) & (px < stop_short)
    long_ = np.full(n, NO_ENTRY, dtype=np.int64)
    short = np.full(n, NO_ENTRY, dtype=np.int64)
    long_[ok_long] = (px[ok_long] + slippage - stop_long[ok_long]).astype(np.int64)
    short[ok_short] = (stop_short[ok_short] - (px[ok_short] - slippage)).astype(np.int64)
    return long_, short

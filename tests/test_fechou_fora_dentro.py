"""Tests for the Bollinger "Fechou Fora Fechou Dentro" strategy."""

from __future__ import annotations

import math

import numpy as np

from strategies import base, fechou_fora_dentro, registry

FLAT = (1000, 1000, 1000, 1000)


def _bars(candles):
    """Candles are (open, high, low, close) tuples, one minute apart."""
    ts = np.datetime64("2026-03-04T09:00", "m") + np.arange(len(candles)).astype("timedelta64[m]")
    o, h, low, c = (np.asarray(col, dtype=np.float64) for col in zip(*candles, strict=True))
    return {"ts": ts, "open": o, "high": h, "low": low, "close": c}


def _closes(*closes):
    return [(c, c, c, c) for c in closes]


def _signals(candles, **change):
    params = {"periodo_bb": 3, "desvios_bb": 1.0, "candle_max": 0}
    params.update(change)
    return fechou_fora_dentro.signals(_bars(candles), params)


def test_bands_match_manual_mean_and_population_std():
    lower, middle, upper = fechou_fora_dentro.bands(np.array([1.0, 2.0, 3.0, 4.0]), 3, 1.0)
    assert np.isnan(lower[:2]).all()
    assert middle[2] == 2.0
    assert math.isclose(upper[2], 2 + math.sqrt(2 / 3))
    assert math.isclose(lower[2], 2 - math.sqrt(2 / 3))


def test_buys_on_close_back_inside_lower_band():
    s = _signals(_closes(100, 100, 100, 90, 100))
    assert list(np.flatnonzero(s.entry_long)) == [4]
    assert not s.entry_short.any()


def test_sells_on_close_back_inside_upper_band():
    s = _signals(_closes(100, 100, 100, 110, 100))
    assert list(np.flatnonzero(s.entry_short)) == [4]
    assert not s.entry_long.any()


def test_close_on_the_band_is_inside():
    # period 2, 1 deviation: the lower band of a falling pair is exactly the close
    s = _signals(_closes(100, 100, 90, 100), periodo_bb=2)
    assert not s.entry_long.any()


def test_two_outside_closes_give_one_entry():
    s = _signals(_closes(100, 100, 100, 90, 85, 100))
    assert list(np.flatnonzero(s.entry_long)) == [5]


def _outside_then_back(outside_range, reentry_range):
    out = (950, 1000, 1000 - outside_range, 900)
    back = (900, 900 + reentry_range, 900, 1000)
    return [FLAT, FLAT, FLAT, out, back]


def test_candle_max_filters_on_the_outside_candle():
    candles = _outside_then_back(outside_range=300, reentry_range=50)
    assert not _signals(candles, candle_max=200).entry_long.any()
    assert list(np.flatnonzero(_signals(candles, candle_max=300).entry_long)) == [4]
    assert list(np.flatnonzero(_signals(candles, candle_max=0).entry_long)) == [4]


def test_candle_max_ignores_a_large_reentry_candle():
    candles = _outside_then_back(outside_range=100, reentry_range=700)
    assert list(np.flatnonzero(_signals(candles, candle_max=200).entry_long)) == [4]


def test_own_exit_at_the_moving_middle():
    # bar 4 re-enters below its middle (943.3); bar 5 closes above the new middle (930)
    candles = _closes(1000, 1000, 1000, 900, 930, 960)
    s = _signals(candles)
    assert list(np.flatnonzero(s.entry_long)) == [4]
    after_entry = np.flatnonzero(s.exit_long[4:]) + 4
    assert list(after_entry) == [5]
    assert not _signals(candles, saida=1).exit_long.any()


def test_own_exit_at_the_moving_middle_for_shorts():
    # bar 4 re-enters above its middle (1056.7); bar 5 closes below the new middle (1070)
    candles = _closes(1000, 1000, 1000, 1100, 1070, 1040)
    s = _signals(candles)
    assert list(np.flatnonzero(s.entry_short)) == [4]
    after_entry = np.flatnonzero(s.exit_short[4:]) + 4
    assert list(after_entry) == [5]
    assert not _signals(candles, saida=1).exit_short.any()


def test_candle_max_filters_on_the_outside_candle_for_shorts():
    out = (1050, 1300, 1000, 1100)  # closes above the upper band, range 300
    back = (1100, 1100, 1000, 1000)
    candles = [FLAT, FLAT, FLAT, out, back]
    assert not _signals(candles, candle_max=200).entry_short.any()
    assert list(np.flatnonzero(_signals(candles, candle_max=300).entry_short)) == [4]


def test_no_signal_while_bands_warm_up():
    s = _signals(_closes(100, 90, 100, 100, 100))
    assert not s.entry_long.any()
    assert not s.exit_long[:2].any()


def test_flat_market_gives_no_entry():
    s = _signals(_closes(100, 100, 100, 100, 100, 100))
    assert not s.entry_long.any()
    assert not s.entry_short.any()


def test_registered_and_defaults_validate():
    assert "fechou_fora_dentro" in [e["modulo"] for e in registry.descobrir()]
    schema = fechou_fora_dentro.params_schema
    assert base.validate(schema, {}) == {"periodo_bb": 20, "desvios_bb": 2.0, "candle_max": 0, "saida": 3}

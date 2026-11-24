"""Tests for the narrow range (NR) candle strategy."""

from __future__ import annotations

import numpy as np

from strategies import base, candle_estreito, registry

WIDE = (1000, 1100, 900, 1000)      # range 200
NR = (1000, 1040, 960, 1000)        # range 80, inside WIDE


def _bars(candles):
    """Candles are (open, high, low, close) tuples, one minute apart."""
    ts = np.datetime64("2026-03-04T09:00", "m") + np.arange(len(candles)).astype("timedelta64[m]")
    o, h, low, c = (np.asarray(col, dtype=np.float64) for col in zip(*candles, strict=True))
    return {"ts": ts, "open": o, "high": h, "low": low, "close": c}


def _signals(candles, **change):
    params = {"nr_candles": 3, "nr_inside": 0, "nr_validade": 3, "nr_stop": 0, "saida": 0}
    params.update(change)
    return candle_estreito.signals(_bars(candles), params)


def _up(close):
    return (1000, close + 10, 990, close)


def _down(close):
    return (1000, 1010, close - 10, close)


def _flat(close=1000):
    return (close, close + 60, close - 60, close)  # range 120: inside WIDE, wider than NR


def test_buys_on_close_above_the_nr_high():
    s = _signals([WIDE, WIDE, NR, _up(1050)])
    assert list(np.flatnonzero(s.entry_long)) == [3]
    assert not s.entry_short.any()


def test_sells_on_close_below_the_nr_low():
    s = _signals([WIDE, WIDE, NR, _down(950)])
    assert list(np.flatnonzero(s.entry_short)) == [3]
    assert not s.entry_long.any()


def test_close_on_the_nr_high_is_not_a_breakout():
    s = _signals([WIDE, WIDE, NR, _up(1040)])
    assert not s.entry_long.any()


def test_range_tie_is_not_narrow():
    tie = (1000, 1100, 900, 1000)
    s = _signals([WIDE, WIDE, tie, _up(1150)], nr_inside=1)
    assert not s.entry_long.any()


def test_nr_needs_the_whole_window():
    # bar 1 is narrower than bar 0 only: with 3 candles there is no window yet
    s = _signals([WIDE, NR, _up(1050)])
    assert not s.entry_long.any()


def test_inside_bar_required_or_optional():
    outside_nr = (1100, 1150, 1070, 1100)  # range 80, high above the previous high
    candles = [WIDE, WIDE, outside_nr, _up(1200)]
    assert not _signals(candles, nr_inside=0).entry_long.any()
    assert list(np.flatnonzero(_signals(candles, nr_inside=1).entry_long)) == [3]


def test_validity_counts_candles_after_the_nr():
    candles = [WIDE, WIDE, NR, _flat(), _flat(), _up(1050)]
    assert list(np.flatnonzero(_signals(candles, nr_validade=3).entry_long)) == [5]
    assert not _signals(candles, nr_validade=2).entry_long.any()


def test_one_entry_per_side_but_the_opposite_breakout_still_signals():
    candles = [WIDE, WIDE, NR, _up(1050), _up(1060), _down(950)]
    s = _signals(candles, nr_validade=5)
    assert list(np.flatnonzero(s.entry_long)) == [3]
    assert list(np.flatnonzero(s.entry_short)) == [5]


def test_a_newer_nr_replaces_the_active_one():
    tighter = (1000, 1020, 980, 1000)  # range 40, inside NR
    candles = [WIDE, WIDE, NR, tighter, _up(1030)]
    s = _signals(candles)
    # 1030 is below the first NR's high (1040) but above the newer one's (1020)
    assert list(np.flatnonzero(s.entry_long)) == [4]


def test_stop_at_the_nr_opposite_end():
    s = _signals([WIDE, WIDE, NR, _up(1050), WIDE, WIDE, NR, _down(950)], nr_validade=1)
    assert s.sl_points[3] == 1050 - 960
    assert s.sl_points[7] == 1040 - 950
    assert s.sl_points[[0, 1, 2, 4, 5, 6]].sum() == 0


def test_menu_stop_sends_no_stop():
    s = _signals([WIDE, WIDE, NR, _up(1050)], nr_stop=1)
    assert np.isscalar(s.sl_points) and s.sl_points == 0


def test_exit_modes():
    candles = [WIDE, WIDE, NR, _up(1050), _down(950)]
    contrary = _signals(candles, nr_validade=5)
    assert list(np.flatnonzero(contrary.exit_long)) == [4]
    assert not _signals(candles, nr_validade=5, saida=1).exit_long.any()
    assert _signals(candles, nr_validade=5, saida=2).virar


def test_warm_up_covers_window_validity_and_previous_candle():
    assert candle_estreito.aquecimento_barras({"nr_candles": 7, "nr_validade": 3}) == 11


def test_registered_and_defaults_validate():
    assert "candle_estreito" in [e["modulo"] for e in registry.descobrir()]
    schema = candle_estreito.params_schema
    assert base.validate(schema, {}) == {"nr_candles": 7, "nr_inside": 0, "nr_validade": 3,
                                         "nr_stop": 0, "saida": 0}
    assert "Própria" not in schema["saida"]["opcoes"]

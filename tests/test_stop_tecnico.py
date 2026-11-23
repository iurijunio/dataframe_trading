"""Technical stop (`stop_tipo = "tecnico"`): behind the last N candles.

Long: below the lowest low of the N timeframe candles closed before the
entry, minus `stop_folga_pct` of the range of the whole set (highest high -
lowest low). Short: the mirror. Entry open at or beyond the level, or fewer
than N closed candles: the trade is not taken.
"""

from __future__ import annotations

import numpy as np

from core.engine import kernel
from core.engine.execution import ExecutionProfile, backtest
from strategies.base import Signals, empty_like
from tests.test_engine import WIN


def _bars(ohlc):
    """M1 bars from 09:00 of a Monday, one per (open, high, low, close)."""
    a = np.asarray(ohlc, dtype=np.int64)
    ts = np.datetime64("2026-01-05T09:00", "ns") + np.arange(len(a)) * np.timedelta64(1, "m")
    return {"ts": ts, "open": a[:, 0].copy(), "high": a[:, 1].copy(),
            "low": a[:, 2].copy(), "close": a[:, 3].copy(),
            "tick_volume": np.zeros(len(a), np.int64), "volume": np.zeros(len(a), np.int64)}


# bar 2 is the signal candle; the entry is at the open of bar 3 (100,000)
OHLC = [
    (100000, 100100, 99900, 100000),
    (100000, 100050, 99800, 99900),
    (99900, 100000, 99850, 99950),
    (100000, 100200, 99990, 100150),
    (100150, 100300, 100100, 100250),
    (100250, 100300, 100200, 100250),
]


def _profile(**kw) -> ExecutionProfile:
    base = dict(entrada_inicio="09:00", entrada_fim="09:05", fechamento="09:05",
                slippage_ticks=0, stop_tipo="tecnico", stop_candles=1,
                stop_folga_pct=0.0, alvo_pontos=5000)
    base.update(kw)
    return ExecutionProfile(**base)


def _signal(n, lado="long", barra=2, virar=False):
    s = empty_like(n)
    s["entry_long" if lado == "long" else "entry_short"][barra] = True
    sig = Signals(**s)
    sig.virar = virar
    return sig


def _run(ohlc=OHLC, lado="long", barra=2, **kw):
    return backtest(_bars(ohlc), _signal(len(ohlc), lado, barra), _profile(**kw), WIN)


# ------------------------------------------------------------ level
def test_one_candle_long_stop_is_the_signal_candle_low():
    r = _run()
    assert r.n_trades == 1
    assert r.trades["entry_px"][0] == 100000
    assert r.trades["stop_fim"][0] == 99850
    assert r.sl_at_entry.tolist() == [150]


def test_one_candle_short_stop_is_the_signal_candle_high():
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (99950, 99960, 99700, 99750)
    ohlc[4] = (99750, 99800, 99600, 99650)
    ohlc[5] = (99650, 99700, 99600, 99650)
    r = _run(ohlc, lado="short")
    assert r.n_trades == 1
    assert r.trades["side"][0] == -1
    assert r.trades["stop_fim"][0] == 100000
    assert r.sl_at_entry.tolist() == [50]


def test_folga_is_a_share_of_the_whole_set_range():
    # bars 1-2: lowest low 99,800, highest high 100,050 -> range 250; 10% = 25
    r = _run(stop_candles=2, stop_folga_pct=10.0)
    assert r.trades["stop_fim"][0] == 99775


def test_short_folga_is_above_the_highest_high():
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (99950, 99960, 99700, 99750)
    r = _run(ohlc, lado="short", stop_candles=2, stop_folga_pct=10.0)
    assert r.trades["stop_fim"][0] == 100075


def test_folga_rounds_away_from_the_entry_to_the_tick():
    # 11% of 250 = 27.5 -> 28 -> 30 at tick 5 (never closer than asked)
    r = _run(stop_candles=2, stop_folga_pct=11.0)
    assert r.trades["stop_fim"][0] == 99770


def test_three_candles_use_the_three_before_the_entry():
    # bars 0-2: lowest low 99,800, highest high 100,100 -> range 300; 10% = 30
    r = _run(stop_candles=3, stop_folga_pct=10.0)
    assert r.trades["stop_fim"][0] == 99770


def test_slippage_moves_the_entry_not_the_level():
    r = _run(slippage_ticks=1)
    assert r.trades["entry_px"][0] == 100005
    assert r.trades["stop_fim"][0] == 99850
    assert r.sl_at_entry.tolist() == [155]


# ------------------------------------------------------------ no trade
def test_gap_below_the_long_stop_is_not_taken():
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (99800, 100200, 99790, 100150)
    assert _run(ohlc).n_trades == 0


def test_open_exactly_at_the_stop_is_not_taken():
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (99850, 100200, 99850, 100150)
    assert _run(ohlc).n_trades == 0


def test_gap_above_the_short_stop_is_not_taken():
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (100050, 100060, 99700, 99750)
    assert _run(ohlc, lado="short").n_trades == 0


def test_fewer_closed_candles_than_n_is_not_taken():
    assert _run(barra=1, stop_candles=3).n_trades == 0
    assert _run(barra=2, stop_candles=3).n_trades == 1


def test_zero_candles_means_no_stop():
    r = _run(stop_candles=0)
    assert r.n_trades == 1
    assert r.trades["stop_fim"][0] == 0


# ------------------------------------------------------------ timeframe
def test_candles_are_the_timeframe_candles_not_minutes():
    # M2: candle 0 = bars 0-1, candle 1 = bars 2-3; signal closes candle 1 at
    # bar 3, entry at bar 4. Two candles = bars 0-3: low 99,800.
    ohlc = [list(b) for b in OHLC]
    ohlc[3] = (99950, 100000, 99900, 99950)
    ohlc[4] = (100000, 100300, 99990, 100250)
    r = _run(ohlc, barra=3, timeframe="M2", stop_candles=2)
    assert r.trades["entry_i"][0] == 4
    assert r.trades["stop_fim"][0] == 99800
    one = _run(ohlc, barra=3, timeframe="M2", stop_candles=1)
    assert one.trades["stop_fim"][0] == 99850


# ------------------------------------------------------------ target and side
def test_target_multiplier_uses_each_side_distance():
    r = _run(alvo_tipo="multiplicador", alvo_razao=2.0)
    assert r.trades["alvo_fim"][0] == 100000 + 2 * 150
    assert r.tp_at_entry.tolist() == [300]


def test_reversal_takes_the_short_side_level():
    """With `virar`, the side comes from the open position: the long exits
    and the short enters on the same open, with the short's own level."""
    ohlc = [
        (100000, 100100, 99900, 100000),
        (100000, 100050, 99950, 100000),
        (100000, 100400, 99990, 100300),
        (100300, 100350, 100100, 100200),
        (100200, 100250, 100000, 100050),
        (100050, 100100, 100000, 100050),
    ]
    s = empty_like(len(ohlc))
    s["entry_long"][0] = True
    s["exit_long"][2] = True
    s["entry_short"][2] = True
    s["entry_long"][2] = True        # both fire: the open long decides "short"
    sig = Signals(**s)
    sig.virar = True
    r = backtest(_bars(ohlc), sig, _profile(), WIN)
    assert r.trades["side"].tolist() == [1, -1]
    assert r.trades["stop_fim"][1] == 100400
    assert r.sl_at_entry.tolist()[1] == 100400 - 100300


def test_exit_reason_is_stop_at_the_technical_level():
    ohlc = [list(b) for b in OHLC]
    ohlc[4] = (100150, 100160, 99800, 99820)
    r = _run(ohlc)
    assert r.trades["reason"][0] == kernel.EXIT_STOP
    assert r.trades["exit_px"][0] == 99850

# "Stop técnico (N candles)" stop type — design

Size: project (delivery 2 of `2026-11-23-fechou-fora-fechou-dentro-design.md`). It touches the
kernel and, through the engine, paper and the real-account orders.

## Intent

The classic stop of "Fechou Fora Fechou Dentro" (and of most candle setups) sits behind the signal
candle. The user wants it as a platform stop type, reusable by every strategy and mineable, next to
pontos / ATR / percentual.

## Decided by the user

- Name "Stop técnico (N candles)"; fields "Candles" (N) and "Folga %", both mineable.
- Long: stop below the lowest low of the N timeframe candles before the entry, minus `Folga %` of the
  range of the **whole set** (highest high − lowest low). Short: mirror (highest high + folga).
- Entry open already beyond the stop (gap): the trade is not taken.

## Goals / non-goals / anti-goals

- Goal: one level computed by the engine; backtest, mining, WFA, Automatic Search, paper and the real
  account all read it from the same place.
- Non-goal: a trailing technical stop (the level is frozen at entry, like every other stop).
- Anti-goal: any change in the result of an existing stop type, plan or golden case
  (`tests/dados/motor_camadas.json`). No `engine.VERSAO` bump: no existing result changes.

## Approaches

- **A — per-side arrays in the kernel (chosen).** The kernel gets the short-side copies of stop,
  target, breakeven and step arrays and picks by the side at entry; a negative stop distance means
  "do not enter". Old stop types pass the same array twice (no copy): identical results.
- B — keep one array and predict the side in Python from the previous bar's signals: wrong when both
  signals fire on the same bar with `virar` (the kernel picks the side from the open position).
- C — mask the signals in Python for the gap: same side-prediction flaw, and the target multiplier
  (target = stop × ratio) would still need per-side values.

## Builder's calls (marked as such)

- Stored values: `stop_tipo = "tecnico"`, fields `stop_candles` (default 1 = the signal candle) and
  `stop_folga_pct` (default 0).
- The N candles are the last N **closed** timeframe candles at the entry minute (`vela_do_nivel`, the
  ATR rule) — on M15 the signal candle and the N−1 before it; they may span the previous session.
- Folga in points: `rint(range × pct / 100)`, rounded up to the tick; the level is rounded away from
  the entry to the tick (as the percentual stop does).
- Entry open **at or beyond** the level, or fewer than N closed candles: no trade.
- `stop_candles` ≤ 0 means no stop (the platform convention for 0); the screen's minimum is 1.
- A strategy's own `sl_points` (> 0) still overrides, on both sides, as for every stop type — the
  technical stop's "no entry" included: the strategy then owns its stop.
- Left as is (architecture review): the kernel keeps its flat argument list (Numba; 43 before this
  change), the per-type field lists stay where each type already has them, and the Search screen's
  labels stay in `ui/assets/busca.js` (at its line cap).
- Risk sizing in points (`core/tamanho.py`) treats it as ATR does: not measurable up front.
  The demo/real stop cost uses the median paper distance, as ATR and percentual do.
- Automatic Search: type off by default (existing searches unchanged); the main value is Folga %
  (0–50, step 10), the sub-range is Candles (1–5, step 1), reusing the ATR period gene.
- Sidebar mining range: Candles 1–10 step 1; Folga 0–50 step 5.

## Files

- `core/engine/kernel.py`, `core/engine/execution.py` (+ new `core/engine/levels.py`: the stop/target
  distance builders, moved out of `execution.py`, which is at its line cap).
- `core/ao_vivo.py`, `core/papel.py`, `core/aleatorio.py`, `core/tamanho.py` (unchanged rule, test),
  `core/optimizer.py`, `core/wfa_runner.py`.
- `core/busca/catalogo.py`, `core/busca/espaco.py`, `core/busca/detalhe.py`, `ui/assets/busca.js`,
  `ui/callbacks_busca.py`.
- `ui/components/catalogo.py`, `ui/components/controls.py`, `ui/cb_pesquisa/*` (menu, r_menu,
  r_backtest, combinacao, base), new `ui/texts.py` (on-screen hints), `core/busca/grupos.py`.
- Tests: `tests/test_stop_tecnico*.py`, a technical config in `tests/test_papel_motor.py`; the WIN
  screen reference (`tests/dados/telas_win/parametros.json`) re-recorded for the new option and block.

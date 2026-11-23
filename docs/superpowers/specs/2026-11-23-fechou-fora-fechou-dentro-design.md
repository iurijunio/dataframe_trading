# "Fechou Fora Fechou Dentro" strategy and short parameter labels — design

Size: small change (delivery 1 of 2). Delivery 2 (the "Stop técnico (N candles)" stop type) has its
own design later; it is recorded here only so this delivery does not block it.

## Intent

The user wants the well-known Bollinger setup "Fechou Fora Fechou Dentro" in the catalog to mine it
right away. A candle closes outside a band, the next closes back inside, and the platform enters at
the following open. The target is the middle band. The user also wants short parameter labels as a
rule for every new strategy ("Período", not "Período das Bandas de Bollinger").

## Goals

- New strategy `strategies/fechou_fora_dentro.py`, label "Fechou Fora Fechou Dentro".
- Signal (long; short is the mirror on the upper band): `close[i-1] < lower[i-1]` and
  `close[i] >= lower[i]`. Entry at the open of `i+1` (the engine's standard look-ahead lock).
- Own exit (saída mode 3, "própria", the default): a long leaves when a candle closes at or above
  the **current** middle band; the exit happens at the next open. The middle moves bar by bar, so this
  is a signal exit, not a fixed target.
- Parameters, all mineable, with short labels:
  - `periodo_bb` "Período", default 20.
  - `desvios_bb` "Desvios", default 2.0 (float).
  - `candle_max` "Candle máx. (pts, 0 desliga)", default 0: the **candle that closed outside**
    (`i-1`) must have `high - low <= candle_max`. That candle carries the force against the entry;
    the user chose it over the re-entry candle.
  - `saida` from `strategies/saida.py`, `propria=True`, default 3.
- Exit and target stay **independent** (user decision): the platform target and stop keep working
  on top of the own exit; whichever comes first closes. "Only the platform target" = Saída "não sai".
- Short-label rule written in `.claude/rules/engine-strategies.md` and enforced by a test.

## Non-goals

- The "Stop técnico (N candles)" stop type — delivery 2 (engine, paper, live/real orders, Automatic
  Search, risk sizing, sidebar). Until then this strategy runs with the existing stops.
- Renaming labels of existing strategies (the user asks for that separately, if at all).

## Anti-goals

- Changing results of any saved plan or existing strategy.
- A fixed target at the signal-candle middle (rejected: the user chose the moving middle).

## Decisions recorded for delivery 2 (Stop técnico)

New entry in the stop list, reusable by every strategy: "Stop técnico (N candles)", fields "Candles"
(N) and "Folga %". Long: below the lowest low of the N candles before entry, minus `Folga %` of the
**range of the whole set** (highest high − lowest low). Short: mirror. If the entry open is already
beyond the stop (gap), the trade is not taken. Both fields mineable.

## Approaches considered (delivery order)

- **B — strategy first, stop later (chosen by the user):** mining starts now with the existing stops.
- A — stop first: safer isolation of the real-account path, but delays mining.
- C — everything together: one large change, hard to review and to pin a failure on.
- Stop inside the strategy: rejected, it would not join the stop list nor serve other strategies.

## Builder's calls (marked as such)

- Band standard deviation is the population one (ddof = 0), as in MT5's Bollinger.
- SMA is not recursive: no `aquecimento_barras` needed; NaN until the window is full.
- Short-label test: a parameter label is at most 30 characters, excluding the shared `saida` field;
  strategies existing on 2026-11-23 are listed as legacy exceptions in the test.

## Workflow (agreed with the user)

Lean flow: a new, isolated file touching no account, database or existing strategy.

- Failing tests first (signal, own exit at the moving middle, `candle_max` filter, no look-ahead),
  then the implementation, then the short-label test.
- Quick mutation done inline (break the signal on purpose, confirm the tests fail, restore).
- No separate reviewer agent for this delivery (it returns for delivery 2, which touches real orders).
- Whole suite once at the end: several tests iterate over every registered strategy.
- Sidebar fields, mining and backtest checked in a copy of the app, with a screenshot.

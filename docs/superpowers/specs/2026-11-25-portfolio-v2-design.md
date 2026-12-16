# Portfolio v2 — part 1 design

Status: draft for the owner's final approval (2026-11-25).
Approved mockup: `modelo_3c.html` (scratchpad `portfolio_mockups/`; the richer `modelo_3b.html`
is kept for part 2 and must not be deleted).

## 1. Intent

The current Portfolio screen is ugly, heavy and thin on statistics. Its biggest gap: the owner
cannot see **how each strategy is doing since it went live**, compared with its own history. They
stop re-running the WFA once a strategy joins a portfolio, so the stored WFA trades end on the day
the WFA ran and everything after is invisible.

Part 1 rebuilds the screen as an isolated, maintainable module whose first job is that answer:
history × live ("no ar") for every strategy and for the combined portfolio, on one light screen.

On screen a member is called **"estratégia"**, never "variante" (owner's request). Code keeps the
English `variant` naming where it already exists.

## 2. Goals, non-goals, anti-goals

Goals
- `core/portfolio/` as a package with three isolated layers: registry (existing, unchanged),
  `analysis/` (pure calculation) and `data/` (database reading), joined by one contract module.
- The **continuation** of each strategy: its active plan run over the bars after its last WFA trade.
- The approved 3c screen in `ui/portfolio/`, beside the old screen until the owner approves it.
- Fast: heavy work cached; small callbacks with few outputs.

Non-goals (part 1)
- The "within expected" visual (replaces the mockup's status chip).
- The tabs of mockup 3b (Comparativo, Métricas, Risco, Correlação, Simulação, E se…). They are
  part 2 and will be reviewed by the owner first. The old screen keeps those functions meanwhile.
- Paper, demo and real results. Still to be discussed with the owner; not designed here.
- Deleting the old screen, its tests and `docs/superpowers/specs/2026-09-23-portfolio-correlacao-design.md`
  (last step, after approval).

Anti-goals (a failure even if it works)
- Writing anything to the database from the Portfolio screen or its calculations.
- Any behavior change in the registry used by Ao vivo, the package export and the capture.
- A screen slower than today, or a chart where the combined line flattens the strategies.
- Numbers that disagree between the cards, the KPI strip and the chart.

## 3. Constraints

- Project rules: `AGENTS.md`, `.claude/rules/portfolio.md`, `ui.md`, `small-code.md`,
  `capture-paper.md` (paper = a backtest built with the plan's profile; warm-up rules).
- Owner's global standard (stricter, applies to every new file): file ≤ 300 lines, function
  ≤ 40 lines, ≤ 5 parameters, no `_private` used outside its file, no swallowed exception, English
  in the repo, on-screen Portuguese from a single module, tests mirror the folders.
- `core/` never imports Dash. Tests never touch `data/database.duckdb` (fixture `banco`).
- DuckDB: many readers or one writer; the real app and the capture may be running.
- Money on screen with `cartao.dinheiro(v, moeda)`; mixed-currency portfolios keep raising
  `MoedaMista` and the screen shows its message.
- Combined curve: trades of all members interleaved by real exit time (portfolio rule).

## 4. Approaches considered

Package layout (owner picked **A**)
- **A — move `core/portfolio.py` to `core/portfolio/__init__.py` byte-for-byte.** Every
  `from core import portfolio as P`, private name and monkeypatch keeps working. New code lives in
  `core/portfolio/analysis/` and `core/portfolio/data/`. Chosen: zero risk to the live operation.
- B — split the registry into `registry.py` and re-export it. Cleaner now, but touches how the live
  operation imports the registry; left for a later, separate delivery.
- C — a new name (`core/portfolio_v2/`). No risk, but an ugly permanent name.

Source of the "live" trades (chosen: plan backtest)
- **Run the active plan's strategy over the bars (read-only)**, the same way
  `core/papel_backtest.py::_backtest` does, and keep trades that enter after the last WFA trade.
  Chosen: needs no WFA re-run and matches what paper/real would have done.
- Re-run the WFA: rejected — the owner does not do it and it would change the history.
- Read `papel_operacoes`: rejected for part 1 — paper/demo/real are out of scope and paper only
  exists for days the capture ran.

Screen (owner picked **3c**, from three models: one-page dashboard, tabs, per-strategy cards)
- 3c: left column of cards (own scroll) + KPI strip + equity chart. Details in §6.

## 5. Decided behavior

### 5.1 The cut ("no ar")
- Per strategy: `cut = exit_ts of the last trade in wfa_trades` of the WFA of its **active plan**
  (holdout included). Trades with `entry_ts > cut` are "no ar"; the rest are "histórico".
- Combined portfolio: the cut is the **earliest** member cut (when the first strategy went live).
  The combined "no ar" period therefore mixes live strategies with ones still in history; the per-
  strategy ticks on the chart show who went live when.
- A member with no active plan or no WFA trades is listed (card in its "sem plano ativo" /
  "sem trades no walk-forward" state) but contributes nothing; the screen shows the existing warnings.
- **Only the portfolio capital counts** (owner, 2026-11-25). The plan capital of each strategy is
  never used by this screen: every strategy's curve, % and drawdown % are on the portfolio capital,
  like the combined. A plan with no capital does not block a member. With no portfolio capital set,
  no line, card number or KPI is drawn (cards say "sem capital do portfólio").

### 5.2 Continuation run
- Profile and parameters from `papel.perfil_do_plano(plan)` — never `ExecutionProfile.from_config`.
- **Size: always 1 contract** (owner's decision: every strategy trades 1 contract). The
  continuation runs with 1 contract, and every history trade is brought to 1 contract
  (`liquido / contratos`, same for `bruto` and `custo`). History and live are then the same size,
  the curve does not jump at the cut, and the history may differ from the WFA screen's R$ values.
- Bars from the database (`prepare_bars`), full history, so recursive indicators warm up exactly
  as in the backtest; strategy module loaded the same way paper loads it.
- Closed trades only; an open trade at the last bar is not counted.
- Same rules paper applies (daily limits / circuit breaker exactly as paper does, no more, no
  less) — the continuation must be what paper would have produced. (Owner confirmed.)
- No "code changed" check: strategies are never edited (a change becomes a new strategy), so the
  continuation ignores the plan's `codigo_hash` (owner's decision).
- Members counted: every member with an active plan, whatever its stage or on/off switch, as the
  old screen does; the active plan (not the plan in force) is the one run. The exclude switch
  covers the rest. (Owner confirmed.)
- First load: the history appears at once; the continuation fills in when its run finishes
  (loading state on the cards/curve). Later loads come from the cache. (Owner confirmed.)
- Read-only. Nothing is stored in the database.
- Cache key: `(plano_id, engine.VERSAO, last bar ts)`. New bars, a new plan or a new engine
  invalidate it. In-process memory cache is enough.

### 5.3 Numbers on screen (3c)
- **KPI strip** (combined, all included members): lucro líquido, max drawdown, profit factor,
  sharpe, win rate, trades — total value plus a "no ar" line. Same ruler as everywhere:
  `core/metrics.resumo` on the interleaved combined trades from the portfolio capital.
- **Cards** (combined first, then each strategy): name, timeframe, "No ar desde" (no capital on
  strategy cards; the combined card shows the portfolio capital),
  sparkline with the cut, and histórico × no ar for lucro por trade, profit factor,
  win rate, plus a variation column. The combined card also shows "pregões no ar".
- **Variation rule:** only for per-trade or ratio metrics (lucro por trade, profit factor, win rate,
  sharpe). Totals (lucro líquido, trades, custo) and test statistics never get a variation arrow —
  the history spans years and "no ar" months, so totals would always look like a drop.
- **No "dentro / abaixo / fora do esperado" chip in part 1.** The owner wants a visual answer to
  "is the live period within what the history predicts"; it is designed in part 2. The mockup's
  chip is not built now.
- **Exclude switch ("E se" light):** a switch on each strategy card removes it from the combined
  KPIs, combined curve and combined card **without** touching the registry. While anything is
  excluded the combined card shows "simulado", the KPI strip shows the variation vs. the real
  portfolio, and a "restaurar tudo" icon appears. Exclusions live only in the browser session.

### 5.4 Chart
- One line per strategy + the combined line; thin lines (strategies ~1 px, combined ~1.6 px).
- History faded, "no ar" in full color, a marker on each strategy's cut; light yellow band,
  dashed vertical line and "NO AR" label from the combined cut — same language as the WFA holdout
  (`ui/components/wfa_panel.py::curva`).
- Toggle **% | R$**: both over the portfolio capital, for every line. % starts every line at 0 %;
  R$ starts every line at the portfolio capital (the dotted base line), so a strategy and the
  combined read on the same scale. Default %.
- Legend chips with an eye to hide each line (combined included); single line, horizontal scroll.
- Zoom: drag on x, range slider below, shortcuts Tudo / 2 anos / 1 ano / No ar, reset; the visible
  period text stays on one line at the right of the header.
- Selecting a card highlights its line and fades the others.

### 5.5 Layout and text
- Exactly the approved 3c, measurements included (rules: an approved prototype is a contract).
- Top bar: portfolio select + "+" icon (new portfolio), capital + disk icon "Salvar", strategy
  select + "Adicionar estratégia". No page title, no "Estratégias" heading.
- Removing a member: trash icon on the card (asks for confirmation, as today).
- No visible explanatory text; explanations only in the (?) with a good and a bad range.
- All Portuguese strings in `ui/portfolio/texts.py`.

## 6. Structure

```
core/portfolio/
  __init__.py            registry, moved unchanged from core/portfolio.py
  analysis/              pure: numpy + core/metrics only; no DB, no Dash
    contracts.py         frozen input dataclasses (Trade, MemberInput, PortfolioInput, Pending, Notice) + enums
    periods.py           cut per member and combined; split history / live
    curves.py            per-member and combined curves (R$ and %), interleaved by exit time
    performance.py       histórico × no ar metrics; variation rule
    report.py            PortfolioInput (+ excluded ids) → PortfolioReport (report dataclasses live here)
  data/                  the only layer that reads the database
    members.py           members + active plan + WFA id (uses the registry)
    history.py           wfa_trades of the active plan
    continuation.py      plan run after the cut (§5.2)
    cache.py             continuation cache (§5.2)
    load.py              load(portfolio_id) → PortfolioInput
ui/portfolio/
  ids.py  texts.py  layout.py  figures.py
  sections/  topbar.py  kpis.py  cards.py  chart.py
  callbacks/ select.py  members.py  exclude.py  chart.py
tests/portfolio/analysis/ …  tests/portfolio/data/ …  tests/ui_portfolio/ …   (mirroring)
```

Dependency direction: `ui/portfolio` → `core.portfolio.data.load` → `PortfolioInput` →
`core.portfolio.analysis.report` → `PortfolioReport` → `ui/portfolio`. `analysis` never imports
`data`, the registry or `db_manager`; tests build `PortfolioInput` by hand. Excluding a strategy
re-runs only `report` on the cached input — no database access.

Wiring: a temporary menu entry beside the old "Portfólio" (for example "Portfólio (novo)") until
approval; the old screen stays intact.

## 7. Left to the builder

- Exact dataclass fields, function names and file split inside the sizes above.
- Where the report cache lives in the UI and how a callback receives the excluded ids (store).
- Plotly specifics (range slider, `uirevision` to keep zoom, hover).
- Tests per the high-impact flow in `AGENTS.md` (failing test → code → mutation → review), the
  WIN screens reference check, and `scripts/check_changes.py`.
- Moving the old spec to history and the deletion of the old screen are separate, later steps.

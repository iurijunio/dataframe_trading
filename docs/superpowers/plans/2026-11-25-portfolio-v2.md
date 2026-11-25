# Portfolio v2 (part 1) Implementation Plan

Status: active

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A new, isolated Portfolio screen that shows each strategy's history × live ("no ar")
continuation, beside the old screen.

**Architecture:** `core/portfolio/` becomes a package: the registry (moved unchanged) +
`data/` (the only DB reader; builds a `PortfolioInput`) + `analysis/` (pure; turns it into a
`PortfolioReport`). `ui/portfolio/` only draws the report. Contracts are frozen dataclasses in
`core/portfolio/analysis/contracts.py`.

**Tech Stack:** Python 3.13, numpy, DuckDB, Dash 4 + Plotly, pytest.

**Spec:** `docs/superpowers/specs/2026-11-25-portfolio-v2-design.md`
**Approved mockup (layout contract):** `modelo_3c.html` in the session scratchpad
`portfolio_mockups/` — copy it to `docs/superpowers/plans/assets/portfolio-v2-3c.html` in Task 9
so it travels with the plan.

## Global Constraints

- Every new file ≤ 300 lines, function ≤ 40 lines, ≤ 5 parameters (excluding self/cls); no
  `_private` name used from another file; no swallowed exception (`except` logs or re-raises).
- Everything in the repo in English; on-screen Portuguese only in `ui/portfolio/texts.py`.
- `core/` never imports Dash; `core/portfolio/analysis/` imports only numpy, stdlib,
  `core.metrics` and its own package — never `data/`, the registry or `db_manager`.
- Nothing in this feature writes to the database. Tests never touch `data/database.duckdb`
  (autouse isolation + `banco` fixture).
- On screen a member is "estratégia", never "variante".
- Size: everything per **1 contract** — history trades divided by their `contratos`; the
  continuation runs with `contratos=1`.
- Cut per strategy = `exit_ts` of the last `wfa_trades` row of its active plan's WFA; live =
  `entry_ts > cut`. Combined cut = earliest member cut.
- Members counted: every member with an active plan, any stage, on or off.
- Combined trades interleaved by real exit time (`.claude/rules/portfolio.md`).
- Money via `cartao.dinheiro(v, moeda)`; `MoedaMista` message shown as today.
- Variation arrows only for `profit_per_trade`, `profit_factor`, `win_rate`, `sharpe`.
- Commits on `feat/portfolio-v2` only, files added by path, message via `git commit -F <file>`.

## Review Focus

1. Member with active plan but **zero WFA trades** (no cut) → card shown with a "sem trades"
   state, no crash, excluded from combined. Test in Task 3.
2. **No live trades yet** (cut is the last bar) → live stats "—", no variation arrow, curve has no
   yellow segment. Test in Task 3.
3. **Every member excluded** by the switch → KPIs "—", empty-chart message, "restaurar" visible.
   Test in Task 4.
4. **Portfolio capital not set** → per-strategy cards still work; KPI strip and combined line
   show the "defina o capital" warning. Test in Task 4.
5. **Continuation run fails** for one strategy (module import error, no bars) → that card shows
   history only plus a warning; others unaffected. Test in Task 6.

---

### Task 1: Registry becomes a package (no behavior change)

**Files:**
- Move: `core/portfolio.py` → `core/portfolio/__init__.py` (`git mv`, zero edits)
- Create: `core/portfolio/analysis/__init__.py`, `core/portfolio/data/__init__.py` (docstring only)
- Modify: `tests/test_harness_rules.py` (3 entries `core/portfolio.py` → `core/portfolio/__init__.py`)
- Modify: `.claude/rules/portfolio.md` frontmatter paths: add `core/portfolio/**`, `ui/portfolio/**`
- Modify: `scripts/check_changes.py` only if the moved path stops mapping to the same checks

- [ ] **Step 1:** `git mv core/portfolio.py core/portfolio/__init__.py`; create the two empty packages.
- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest -q tests/test_harness_rules.py` — expect
  the 3 path entries to FAIL; update them; re-run → PASS.
- [ ] **Step 3:** Run the whole suite `.venv/Scripts/python.exe -m pytest -q` → same result as on
  `master` before the move (record the baseline first).
- [ ] **Step 4:** Commit (`refactor(portfolio): registry becomes a package, unchanged`).

### Task 2: Contracts and periods

**Files:**
- Create: `core/portfolio/analysis/contracts.py`, `core/portfolio/analysis/periods.py`
- Test: `tests/portfolio/analysis/test_periods.py` (+ `tests/portfolio/__init__.py`,
  `tests/portfolio/analysis/__init__.py`)

**Interfaces — Produces:**
```python
@dataclass(frozen=True)
class Trade:            # per 1 contract
    entry_ts: datetime; exit_ts: datetime; net: float; cost: float

@dataclass(frozen=True)
class MemberInput:
    variant_id: int; name: str; timeframe: str | None
    capital: float | None              # plan capital
    has_active_plan: bool
    recorded_anyway: bool; pending: tuple   # "gravado mesmo assim" mark + its pendencias
    history: tuple[Trade, ...]; live: tuple[Trade, ...]
    live_status: str                   # "ok" | "pending" | "failed"
    warnings: tuple[str, ...] = ()

@dataclass(frozen=True)
class PortfolioInput:
    portfolio_id: int; name: str; capital: float | None; currency: str
    members: tuple[MemberInput, ...]; last_bar_ts: datetime | None
    live_sessions_by_day: tuple[date, ...]   # trading_days after the earliest cut
    warnings: tuple[str, ...] = ()
```
`periods.py`:
- `member_cut(history: tuple[Trade, ...]) -> datetime | None` — max `exit_ts`, `None` if empty.
- `combined_cut(cuts: Iterable[datetime | None]) -> datetime | None` — earliest non-None.
- `split(trades, cut) -> tuple[tuple[Trade, ...], tuple[Trade, ...]]` — `(entry_ts <= cut, entry_ts > cut)`;
  `cut=None` → everything is history.

- [ ] **Step 1: failing tests:** `test_member_cut_is_last_exit`, `test_member_cut_none_without_trades`,
  `test_combined_cut_is_earliest`, `test_split_uses_entry_after_cut` (a trade entering 1 s after
  the cut is live; one entering at the cut is history).
- [ ] **Step 2:** run → FAIL (import error).
- [ ] **Step 3:** implement both files.
- [ ] **Step 4:** run → PASS. **Step 5:** commit.

### Task 3: Performance per period and per member

**Files:** Create `core/portfolio/analysis/performance.py`; Test `tests/portfolio/analysis/test_performance.py`

**Interfaces — Produces:**
```python
@dataclass(frozen=True)
class PeriodStats:
    trades: int; net_profit: float | None; max_drawdown: float | None
    max_drawdown_pct_capital: float | None; profit_factor: float | None
    win_rate: float | None; sharpe: float | None; profit_per_trade: float | None
EMPTY: PeriodStats                       # trades=0, everything else None
VARIATION_KEYS = ("profit_per_trade", "profit_factor", "win_rate", "sharpe")
def period_stats(trades: tuple[Trade, ...], capital: float) -> PeriodStats
def variation(history: PeriodStats, live: PeriodStats) -> dict[str, float | None]
```
- `period_stats` = `core.metrics.resumo([t.net], [t.cost], [t.exit_ts], capital)` mapped:
  `lucro_liquido→net_profit`, `max_drawdown`, `max_drawdown_pct_capital`, `profit_factor`,
  `win_rate`, `sharpe`, `expectativa→profit_per_trade`. Trades sorted by `exit_ts` first.
  Live stats use the same base `capital` (DD % of the base capital).
- `variation[k] = (live−hist)/|hist|·100`; `None` when either side is `None`, hist is 0 or ±inf.

- [ ] **Step 1: failing tests:** `test_period_stats_matches_metrics_resumo` (same numbers as
  `metrics.resumo` for a 5-trade list); `test_empty_period_is_EMPTY`;
  `test_variation_only_for_ratio_keys` (keys == VARIATION_KEYS, no `net_profit`);
  `test_variation_none_when_history_zero_or_inf`; Review Focus 2:
  `test_no_live_trades_gives_empty_live_and_no_variation`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 4: Curves and the report

**Files:** Create `core/portfolio/analysis/curves.py`, `core/portfolio/analysis/report.py`;
Tests `tests/portfolio/analysis/test_curves.py`, `tests/portfolio/analysis/test_report.py`

**Interfaces — Produces:**
```python
@dataclass(frozen=True)
class Curve:
    ts: tuple[datetime, ...]; money: tuple[float, ...]; pct: tuple[float, ...]
    cut: datetime | None
def curve(trades: tuple[Trade, ...], capital: float, cut: datetime | None) -> Curve
    # starts with a point at the first exit with the capital; money = capital + cumsum(net);
    # pct = (money − capital) / capital · 100
def interleave(groups: Iterable[tuple[Trade, ...]]) -> tuple[Trade, ...]   # sorted by exit_ts

@dataclass(frozen=True)
class MemberReport:
    variant_id: int; name: str; timeframe: str | None; capital: float | None
    state: str        # "ok" | "no_plan" | "no_capital" | "no_trades"
    excluded: bool; cut: datetime | None; live_status: str
    history: PeriodStats; live: PeriodStats; variation: dict[str, float | None]
    curve: Curve | None; recorded_anyway: bool; pending: tuple

@dataclass(frozen=True)
class CombinedReport:
    cut: datetime | None; live_sessions: int
    total: PeriodStats; live: PeriodStats; history: PeriodStats
    variation: dict[str, float | None]; curve: Curve | None
    baseline_total: PeriodStats | None   # all-included total, only when something is excluded

@dataclass(frozen=True)
class PortfolioReport:
    portfolio_id: int; name: str; currency: str; capital: float | None
    combined: CombinedReport | None      # None when capital is not set
    members: tuple[MemberReport, ...]; excluded: frozenset[int]; warnings: tuple[str, ...]

def build_report(data: PortfolioInput, excluded: frozenset[int] = frozenset()) -> PortfolioReport
```
- Member state: no active plan → `no_plan`; capital None → `no_capital`; no history → `no_trades`.
  Only `ok` members that are not excluded enter the combined.
- Combined: capital = portfolio capital; trades = interleave of included members' history+live;
  `cut` = `combined_cut`; `live_sessions` = count of `data.live_sessions_by_day` after that cut.
- KPI variation when `excluded` is non-empty is computed in the UI from `total` vs `baseline_total`.

- [ ] **Step 1: failing tests:** `test_curve_pct_starts_at_zero_and_uses_own_capital`;
  `test_interleave_orders_by_exit_across_members` (rule: never one member after the other);
  `test_report_member_states` (no_plan / no_capital / no_trades / ok); Review Focus 1:
  `test_member_without_wfa_trades_is_no_trades_and_out_of_combined`; Review Focus 3:
  `test_all_excluded_gives_empty_combined_stats`; Review Focus 4:
  `test_no_portfolio_capital_keeps_members_and_combined_none`;
  `test_excluding_changes_total_and_keeps_baseline`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 5: Data — members and history

**Files:** Create `core/portfolio/data/members.py`, `core/portfolio/data/history.py`;
Create `tests/portfolio/factory.py` (public seeding helpers, built from the private helpers in
`tests/test_portfolio.py` — do not import those); Tests `tests/portfolio/data/test_members.py`,
`tests/portfolio/data/test_history.py`

**Interfaces — Produces:**
```python
# members.py
@dataclass(frozen=True)
class MemberSource:
    variant_id: int; name: str; has_active_plan: bool; plano_id: int | None
    wfa_id: int | None; symbol: str | None; plan: dict | None   # plano.detalhes(...)
    recorded_anyway: bool; pending: tuple
def member_sources(portfolio_id: int) -> tuple[MemberSource, ...]
    # from core.portfolio.membros() + variantes.plano_ativo() + plano.detalhes()
# history.py
def history_trades(con, wfa_id: int) -> tuple[Trade, ...]
    # wfa_trades ordered by exit_ts, n; net = liquido / max(contratos, 1); cost likewise
```
- `factory.py`: `seed_portfolio(name, capital) -> int`, `seed_member(portfolio_id, name, wfa_id,
  trades: list[tuple[datetime, datetime, float, int]]) -> int` (entry, exit, liquido, contratos),
  `seed_bars(symbol, start: datetime, n_days: int)` (M1 bars + `trading_days` rows in the
  isolated DB, used by Tasks 6–7). Continuation tests load a stub strategy module
  `tests/portfolio/stub_strategy.py` (follows `strategies/base.py`; enters every N bars) by
  monkeypatching the loader used in `continuation.py`.

- [ ] **Step 1: failing tests:** `test_history_divides_by_contracts` (liquido 300 with 3 contracts
  → net 100); `test_history_ordered_by_exit`; `test_member_sources_carry_plan_and_wfa`;
  `test_member_without_active_plan_has_no_plan`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 6: Data — continuation and cache

**Files:** Create `core/portfolio/data/continuation.py`, `core/portfolio/data/cache.py`;
Tests `tests/portfolio/data/test_continuation.py`, `tests/portfolio/data/test_cache.py`

**Interfaces — Produces:**
```python
def continuation_trades(con, plan: dict, symbol: str, cut: datetime) -> tuple[Trade, ...]
class ContinuationCache:
    def get(self, key: tuple) -> tuple[Trade, ...] | None
    def put(self, key: tuple, trades: tuple[Trade, ...]) -> None
def cache_key(plano_id: int, last_bar_ts: datetime) -> tuple   # (plano_id, engine.VERSAO, last_bar_ts)
CACHE: ContinuationCache   # module-level, in-process
```
- Run: `estrat, perfil = papel.perfil_do_plano({**plan, "contratos": 1})`;
  `bars = prepare_bars(con, symbol)` (database, full history);
  module = `strategies.registry.carregar(plan["strategy"])`;
  `res = run_strategy(bars, mod, estrat, perfil, db.load_instrument_yaml(symbol))`;
  money from `metrics.monetize(res)`; keep `entry_ts > cut` and `reason != EXIT_DATA_END`
  (`core/engine/kernel.py`) — an open trade at the last bar is not counted.
  No circuit-breaker logic: paper does not apply one in its calculation (same as paper).
- No hash check (owner's decision). Read-only connection.

- [ ] **Step 1: failing tests:** with a small synthetic bar set seeded in the isolated DB
  (`tests/portfolio/factory.py::seed_bars`) and a strategy that enters every N bars:
  `test_continuation_keeps_only_after_cut`; `test_continuation_runs_one_contract` (contratos in
  the plan = 3 → result equals the 1-contract run); `test_open_trade_at_last_bar_is_dropped`;
  `test_cache_key_changes_with_new_bar_and_engine_version`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 7: Data — load

**Files:** Create `core/portfolio/data/load.py`; Test `tests/portfolio/data/test_load.py`

**Interfaces — Produces:**
```python
def load(portfolio_id: int, with_live: bool = True) -> PortfolioInput
```
- One read-only connection. Members via `member_sources`; history via `history_trades`; cut via
  `periods.member_cut`; live via the cache or `continuation_trades` when `with_live`, else
  `live_status="pending"` and empty live. Currency via the registry's `moeda(portfolio_id)`
  (`MoedaMista` propagates). `live_sessions_by_day` from `trading_days` (symbol of the members,
  `date > combined cut`, `is_partial` false). `last_bar_ts` = max `last_ts` of `trading_days`.
- A continuation exception for one member → `live_status="failed"`, a warning naming the
  strategy, logged with `logging.getLogger(__name__).exception`, others continue.

- [ ] **Step 1: failing tests:** `test_load_without_live_is_fast_and_pending`;
  `test_load_with_live_fills_continuation`; Review Focus 5:
  `test_failed_continuation_marks_only_that_member`; `test_mixed_currency_raises_moeda_mista`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → mutation (`mutation` agent on `load`,
  `continuation_trades`, `build_report`) → commit.

### Task 8: Background review of the core

- [ ] **Step 1:** `reviewer` agent on `core/portfolio/analysis/` and `core/portfolio/data/`;
  `architecture-reviewer` on the new packages and contracts. Apply what is valid; re-run
  `tests/portfolio/`; commit.

### Task 9: Screen — texts, ids, chart figure

**Files:** Create `ui/portfolio/__init__.py`, `ui/portfolio/ids.py`, `ui/portfolio/texts.py`,
`ui/portfolio/figures.py`; copy the mockup to `docs/superpowers/plans/assets/portfolio-v2-3c.html`;
Test `tests/ui_portfolio/test_figures.py`

**Interfaces — Produces:**
```python
# figures.py
def equity_figure(report: PortfolioReport, mode: str, hidden: frozenset[str],
                  highlighted: int | None) -> go.Figure      # mode "pct" | "money"
```
- Per member: history trace faded (1 px, alpha .45) + live trace full color from the last point
  before the cut; marker at the cut. Combined: 1.6 px `T.INK`, live part `T.WARN`; `add_vrect`
  band from the combined cut + dashed `add_vline` + "NO AR" annotation (same as
  `ui/components/wfa_panel.py::curva`). Range slider on; `uirevision` = portfolio id so zoom
  survives updates. Highlight: other members' opacity .25.
- `texts.py` holds every label, tooltip (good/bad range) and empty message seen in the mockup.

- [ ] **Step 1: failing tests:** `test_pct_mode_all_lines_start_at_zero`;
  `test_hidden_line_not_drawn`; `test_band_starts_at_combined_cut`;
  `test_no_live_draws_no_band`.
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 10: Screen — sections and layout (mockup 3c, identical)

**Files:** Create `ui/portfolio/layout.py`, `ui/portfolio/sections/{__init__,topbar,kpis,cards,chart}.py`;
Modify `ui/assets/style.css` (new `pv2-` prefixed block only); Test `tests/ui_portfolio/test_sections.py`

- topbar: portfolio dropdown + icon "+" (aria-label "Novo portfólio"), capital text input
  (`type="text"`, `inputMode="numeric"`) + disk icon "Salvar", strategy dropdown +
  "Adicionar estratégia". No page title, no "Estratégias" heading.
- kpis: 6 cards (lucro líquido, max drawdown, profit factor, sharpe, win rate, trades) with the
  "no ar" line and, when something is excluded, the variation vs `baseline_total`.
- cards: combined card first ("simulado" chip when excluded, "pregões no ar"), then one card per
  member: name, timeframe · capital, "No ar desde", sparkline (2× mockup-3 height, 1 px),
  histórico × no ar rows for lucro por trade / profit factor / win rate + variation, chips
  (plano ativo / gravado mesmo assim / sem plano ativo), switch (exclude), trash icon. Left column
  own scroll; "restaurar" icon only while something is excluded.
- chart: header (title + (?), %/R$ segmented, Tudo/2 anos/1 ano/No ar, period text nowrap with
  ellipsis, reset), legend chips with eye in one line with horizontal scroll, `dcc.Graph`.
- Never pass a dict as a child of `html.*` (`ui.md`); money with `cartao.dinheiro`.

- [ ] **Step 1: failing tests:** `test_cards_render_states` (ok / no_plan / no_trades / pending
  live / failed live); `test_kpis_show_variation_only_when_excluded`;
  `test_no_visible_variante_word` (walk the layout, no "variante" in any string).
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit.

### Task 11: Callbacks and wiring

**Files:** Create `ui/portfolio/callbacks/{__init__,select,members,exclude,chart}.py`,
`ui/portfolio/report_cache.py`; Modify `ui/app.py` (menu option `{"label": "Portfólio (novo)",
"value": "portfolio2"}`, panel, stores `pv2-excluded`, `pv2-open`), `ui/cb_pesquisa/r_menu.py`
(show/hide the new panel), `ui/cb_pesquisa/r_resto.py` (register); Test
`tests/ui_portfolio/test_callbacks.py`

- `report_cache.py`: `report_for(portfolio_id, excluded) -> PortfolioReport` keeps the last
  `PortfolioInput` per portfolio; excluding re-runs only `build_report` (no DB).
- Two-phase load: `select` loads `with_live=False` and renders at once; a second callback
  (triggered by the first's store) loads `with_live=True` and re-renders cards/KPIs/chart.
- Each callback ≤ 4 outputs. members: create (+), add, remove (confirm), save capital.
  exclude: switch → store → cards/KPIs/chart; restore clears it. chart: mode, range buttons,
  legend eyes, card highlight.

- [ ] **Step 1: failing tests:** `test_exclude_does_not_touch_registry`;
  `test_second_phase_fills_live`; `tests/test_callbacks_sem_ciclo.py` must still pass.
- [ ] **Steps 2–5:** FAIL → implement → PASS (+ whole suite) → commit.

### Task 12: Screen check and delivery

- [ ] **Step 1:** `.venv/Scripts/python.exe scripts/check_changes.py`; act on it.
- [ ] **Step 2:** With the real app and capture closed: `preview_start` name `dataframe`, open
  "Portfólio (novo)" on a real portfolio; compare with the mockup at 1280 and 1440 (screenshots
  for the record, not sent unless asked); note and restore any numeric field touched.
- [ ] **Step 3:** `scripts/screens_reference.py check` (old screens unchanged).
- [ ] **Step 4:** Whole suite green; delete proofs/scratch created; update
  `docs/agents/state.md` (pending: part 2 tabs, within-expected visual, removal of the old screen).
- [ ] **Step 5:** Commit; warn the owner to close and reopen `iniciar.bat`.

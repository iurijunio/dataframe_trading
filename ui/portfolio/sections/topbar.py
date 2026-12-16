"""The top bar of Portfolio v2: portfolio picker and "+", capital, and adding a strategy.

`render(portfolios, selected_id, capital, currency, addable)` returns the children of the
`ids.TOPBAR` bar. No page title and no headings: the menu already names the screen.
"""

from __future__ import annotations

from dataclasses import dataclass

from dash import dcc, html

from ui.components.cartao import dica, num, simbolo_moeda
from ui.portfolio import ids, texts
from ui.portfolio.icons import icon


@dataclass(frozen=True)
class PortfolioChoice:
    portfolio_id: int
    name: str
    strategies: int


@dataclass(frozen=True)
class StrategyChoice:
    variant_id: int
    name: str
    has_active_plan: bool


def portfolio_label(choice: PortfolioChoice) -> str:
    if choice.strategies == 1:
        return texts.PORTFOLIO_OPTION_ONE.format(name=choice.name)
    return texts.PORTFOLIO_OPTION.format(name=choice.name, count=choice.strategies)


def strategy_label(choice: StrategyChoice) -> str:
    return choice.name if choice.has_active_plan else texts.STRATEGY_OPTION_NO_PLAN.format(name=choice.name)


def field(label: list | str, control, target: str, classes: str = "pv2-fld") -> html.Div:
    return html.Div([html.Label(label, htmlFor=target), control], className=classes)


def portfolio_fields(portfolios: tuple[PortfolioChoice, ...], selected_id: int | None) -> list:
    options = [{"label": portfolio_label(p), "value": p.portfolio_id} for p in portfolios]
    picker = dcc.Dropdown(id=ids.PORTFOLIO_SELECT, options=options, value=selected_id, clearable=False,
                          className="pv2-select")
    plus = html.Button(icon("plus", 16), id=ids.NEW_TOGGLE, n_clicks=0, className="pv2-icbtn pv2-plus",
                       title=texts.NEW_PORTFOLIO,
                       **{"aria-label": texts.NEW_PORTFOLIO, "aria-expanded": "false",
                          "aria-controls": ids.NEW_FORM})
    name = html.Div([dcc.Input(id=ids.NEW_NAME, type="text", className="pv2-inp"),
                     html.Button(texts.CREATE_PORTFOLIO, id=ids.CREATE, n_clicks=0, className="pv2-btn")],
                    className="pv2-inline")
    form = html.Div([html.Label(texts.NEW_NAME, htmlFor=ids.NEW_NAME), name], id=ids.NEW_FORM,
                    className="pv2-fld", style={"display": "none"})
    return [field(texts.PORTFOLIO, picker, ids.PORTFOLIO_SELECT), plus, form]


def capital_label(currency: str) -> str:
    return texts.CAPITAL_FIELD.format(symbol=simbolo_moeda(currency))


def capital_field(capital: float | None, currency: str) -> html.Div:
    label = [html.Span(capital_label(currency), id=ids.CAPITAL_LABEL), dica(texts.CAPITAL_TIP)]
    box = dcc.Input(id=ids.CAPITAL_INPUT, type="text", inputMode="numeric", className="pv2-inp pv2-inp-num",
                    value="" if capital is None else num(capital), debounce=True)
    save = html.Button([icon("save", 15), texts.SAVE], id=ids.CAPITAL_SAVE, n_clicks=0, className="pv2-btn",
                       title=texts.SAVE_CAPITAL, **{"aria-label": texts.SAVE_CAPITAL})
    return field(label, html.Div([box, save], className="pv2-inline"), ids.CAPITAL_INPUT)


def add_field(addable: tuple[StrategyChoice, ...]) -> html.Div:
    options = [{"label": strategy_label(s), "value": s.variant_id} for s in addable]
    picker = dcc.Dropdown(id=ids.ADD_SELECT, options=options, value=None, className="pv2-select")
    add = html.Button(texts.ADD_STRATEGY, id=ids.ADD_BUTTON, n_clicks=0, className="pv2-btn pv2-btn-main")
    return field(texts.STRATEGY, html.Div([picker, add], className="pv2-inline"), ids.ADD_SELECT)


def render(portfolios: tuple[PortfolioChoice, ...], selected_id: int | None, capital: float | None,
           currency: str, addable: tuple[StrategyChoice, ...]) -> list:
    sep = html.Span(className="pv2-sep")
    return [*portfolio_fields(portfolios, selected_id), sep, capital_field(capital, currency),
            html.Span(className="pv2-sep"), add_field(addable)]

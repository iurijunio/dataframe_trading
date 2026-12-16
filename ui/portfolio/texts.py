"""Every text the Portfolio v2 screen shows, in Portuguese; the only place it lives.

On screen a member is called a strategy, never a variant. Templates take
`str.format` fields; money is formatted by the caller with `cartao.dinheiro`.
"""

from __future__ import annotations

from core.portfolio.analysis.contracts import LiveStatus, MemberState, NoticeCode
from ui.components.cartao import simbolo_moeda

# ---- top bar
PORTFOLIO = "Portfólio"
PORTFOLIO_OPTION = "{name} · {count} estratégias"
PORTFOLIO_OPTION_ONE = "{name} · 1 estratégia"
NEW_PORTFOLIO = "Novo portfólio"
NEW_NAME = "Nome"
CREATE_PORTFOLIO = "Criar portfólio"
CAPITAL_FIELD = "Capital ({symbol})"
CAPITAL_TIP = (
    "Capital base do portfólio. As curvas e o drawdown em % partem dele. Padrão: R$ 10.000,00."
)
SAVE_CAPITAL = "Salvar capital"
SAVE = "Salvar"
STRATEGY = "Estratégia"
STRATEGY_OPTION_NO_PLAN = "{name} (sem plano ativo)"
ADD_STRATEGY = "Adicionar estratégia"

# ---- messages of the top bar actions (MoedaMista shows MIXED_CURRENCY via mixed_currency)
NAME_REQUIRED = "Digite um nome para criar o portfólio."
CAPITAL_INVALID = "Capital inválido. Digite um valor maior que zero, ex.: 10.000,00."
REMOVE_BLOCKED = "O portfólio está ligado. Desligue-o antes de remover uma estratégia."
SAVE_FAILED = "Não foi possível salvar agora. Tente de novo em instantes."
LOAD_FAILED = "Não foi possível abrir o portfólio. Tente de novo em instantes."
DRAW_FAILED = "Não foi possível desenhar o portfólio. Escolha o portfólio de novo."
MIXED_CURRENCY = (
    "Não dá para juntar estratégias em {currencies} no mesmo portfólio. "
    "Use um portfólio para cada moeda."
)

# ---- KPI strip (combined portfolio)
KPIS_ARIA = "Portfólio combinado"
KPI_LIVE = "no ar"
KPI_LABELS = {
    "net_profit": "Lucro líquido",
    "max_drawdown": "Max drawdown",
    "profit_factor": "Profit factor",
    "sharpe": "Sharpe",
    "win_rate": "Win rate",
    "trades": "Trades",
}
KPI_TIPS = {
    "net_profit": "Ganhos menos perdas, já com custos. Bom: positivo e crescendo. Ruim: negativo.",
    "max_drawdown": (
        "Maior queda do capital, do topo ao fundo. Bom: abaixo de 10% do capital. "
        "Atenção: 10% a 20%. Ruim: acima de 20%."
    ),
    "profit_factor": (
        "Quanto ganha para cada R$ 1,00 que perde. Bom: acima de 1,3. Ruim: abaixo de 1,0 (perde dinheiro). "
        + "∞: sem perda ainda."
    ),
    "sharpe": "Retorno em relação à oscilação diária. Bom: acima de 1. Ruim: abaixo de 0,5.",
    "win_rate": (
        "Percentual de trades no lucro. Leia junto com o profit factor. Bom: acima de 50% "
        "(ou menos, com ganhos bem maiores que as perdas). Ruim: abaixo de 35%."
    ),
    "trades": "Quantidade de operações. Bom: 100 ou mais. Ruim: menos de 30 (número instável).",
}
NO_CAPITAL = "Defina o capital do portfólio na barra acima para ver o combinado."

# ---- cards column
CARDS_ARIA = "Estratégias"
COMBINED_NAME = "Portfólio combinado"
COMBINED_SHORT = "Combinada"
SIMULATED = "simulado"
LIVE_SESSIONS = "{count} pregões no ar"
LIVE_SESSIONS_ONE = "1 pregão no ar"
COMBINED_SUB = "Capital {money}"
LIVE_SINCE = "No ar desde"
HISTORY = "Histórico"
LIVE = "No ar"
MINI_LABELS = {
    "profit_per_trade": "Lucro por trade",
    "profit_factor": "Profit factor",
    "win_rate": "Win rate",
}
ACTIVE_PLAN = "plano ativo"
RECORDED_ANYWAY = "gravado mesmo assim"
NO_ACTIVE_PLAN = "sem plano ativo"
EXCLUDED = "excluída da simulação"
INCLUDE_ARIA = "Incluir {name} na simulação"
INCLUDE_TITLE = "Incluir na simulação"
REMOVE_ARIA = "Remover {name} do portfólio"
REMOVE_TITLE = "Remover do portfólio"
REMOVE_CONFIRM = "Remover {name} do portfólio? O plano e o histórico da estratégia não mudam."
RESTORE = "Restaurar tudo"
NONE_INCLUDED = "Nenhuma estratégia incluída"
INFINITE = "∞"  # profit factor with no losing trade
INFINITE_TIP = (
    "Profit factor infinito: nenhum trade perdedor ainda. Bom: acima de 1,3 com 30 trades ou mais. "
    "Ruim: abaixo de 1,0."
)
TIP_PLAN = (
    "Estratégia com plano ativo entra nas curvas e nas contas. "
    "Sem plano ativo, fica na lista mas fora dos números."
)
TIP_INCLUDE = (
    "Liga ou desliga a estratégia só nesta análise. Ela continua no portfólio: "
    "curva e números são recalculados sem ela."
)
TIP_HISTORY_LIVE = (
    "Histórico: trades do walk-forward, holdout incluído. No ar: trades depois do último "
    "trade do walk-forward (a estratégia opera de verdade)."
)
TIP_RECORDED_ANYWAY = "Plano gravado passando por cima do veredito da Candidata. Pendências no dia: {items}."
PENDING_ITEM = "{name} ({reason})"
PENDING_SEPARATOR = "; "
PENDING_NONE = "nenhuma registrada"
CARDS_EMPTY_NO_MEMBERS = "Nenhuma estratégia no portfólio. Adicione uma na barra acima."

# Why a card has no numbers (MemberState.OK shows numbers, so it has no text)
MEMBER_STATE = {
    MemberState.NO_PLAN: "sem plano ativo",
    MemberState.NO_CAPITAL: "sem capital do portfólio",
    MemberState.NO_TRADES: "sem trades no walk-forward",
}
MEMBER_STATE_TIPS = {
    MemberState.NO_PLAN: TIP_PLAN,
    MemberState.NO_CAPITAL: "O portfólio não tem capital: sem ele não há curva nem drawdown em %. "
                            "Defina o capital na barra acima.",
    MemberState.NO_TRADES: "O walk-forward do plano ativo não tem trades: não há corte nem curva.",
}
# Live (continuation) state on a card; OK shows the live numbers, so it has no text
LIVE_STATUS = {
    LiveStatus.PENDING: "calculando o período no ar…",
    LiveStatus.FAILED: "no ar indisponível",
}

# Notices: the analysis only gives a code, the words live here
NOTICES = {
    NoticeCode.CONTINUATION_FAILED: (
        "{member}: não foi possível calcular o período no ar. Mostrando só o histórico."
    ),
}
NOTICE_NO_MEMBER = "o portfólio"

# ---- chart panel
CHART_ARIA = "Curva de capital"
CHART_TITLE = "Curva de capital"
CHART_TIP = (
    "Arraste sobre o gráfico para ampliar um período; dois cliques voltam ao tudo. A faixa "
    "abaixo do gráfico também move e estica a janela. Em %, cada linha parte de 0 no capital do "
    "próprio plano (e o portfólio, do capital do portfólio), então dá para comparar o ritmo de todas."
)
UNIT_ARIA = "Unidade"
UNIT_PCT = "%"
PERIOD_ARIA = "Período"
RANGES = {"all": "Tudo", "2y": "2 anos", "1y": "1 ano", "live": "No ar"}
PERIOD_SHOWN = "Período mostrado"
PERIOD_ALL = "Tudo"
PERIOD_SPAN = "{start} a {end}"
RESET_ZOOM = "Resetar zoom"
LEGEND_ARIA = "Linhas do gráfico"
SHOW_LINE = "Mostrar {name}"
HIDE_LINE = "Ocultar {name}"
SHOW_COMBINED = "Mostrar a linha combinada"
HIDE_COMBINED = "Ocultar a linha combinada"
KEY_HISTORY = "histórico"
KEY_LIVE = "no ar"
KEY_BAND = "período no ar"
CHART_LIVE_MARK = " NO AR"
CHART_EMPTY_NO_MEMBERS = "Adicione uma estratégia ao portfólio para ver a curva."
CHART_EMPTY_NO_CAPITAL = "Defina o capital do portfólio na barra acima para ver as curvas."
CHART_EMPTY_NO_TRADES = "Nenhuma estratégia com plano ativo e trades no walk-forward."
CHART_EMPTY_NONE_INCLUDED = NONE_INCLUDED
CHART_EMPTY_ALL_HIDDEN = "Todas as linhas estão ocultas. Ligue uma na legenda."


def mixed_currency(currencies) -> str:
    """MoedaMista on screen, from its currency codes: "R$ e US$", "R$, € e US$"."""
    symbols = [simbolo_moeda(c) for c in sorted(currencies)]
    listed = ", ".join(symbols[:-1]) + " e " + symbols[-1] if len(symbols) > 1 else "".join(symbols)
    return MIXED_CURRENCY.format(currencies=listed)


def notice_text(code: NoticeCode, member: str | None) -> str:
    return NOTICES[code].format(member=member or NOTICE_NO_MEMBER)

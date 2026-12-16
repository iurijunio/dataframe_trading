"""Ordens: aba Avaliação e editor de contratos."""
from __future__ import annotations

from dash import dcc, html

from ..cartao import dica, inteiro, num

from .base import _decimal, _reais, subtitulo


# ================================================================ avaliação
def avaliacao(curva=None, comparativo=None) -> html.Section:
    """The evaluation tab: the comparison table and the result charts."""
    def bloco(*filhos):
        return html.Div(list(filhos), className="op-aval-bloco")
    return html.Section(html.Div([
        bloco(subtitulo("Esperado × Papel × Demo × Real",
                        "Por contrato, só operações fechadas. Cada linha tem a "
                        "faixa boa e a ruim no (?)."),
              comparativo if comparativo is not None else []),
        bloco(curva if curva is not None else []),
    ], className="op-aval-grade"),
        id="av-op-ord-avaliacao", className="op-pane op-pane-avaliacao")


# ================================================== contratos da demo (✎)
def ler_contratos(texto) -> int | None:
    """O campo do editor: vazio volta aos contratos do plano (None); fora
    disso, inteiro de 1 em diante — o resto é ValueError com a frase da
    tela."""
    t = str(texto or "").strip()
    if not t:
        return None
    # isdigit() aceita "²" e dígitos de outras escritas, que int() recusa
    if not (t.isascii() and t.isdigit()) or int(t) < 1:
        raise ValueError("digite um número inteiro de contratos (1 ou mais), ou "
                         "deixe vazio para usar os do plano")
    return int(t)


def contratos_antes(proprio, plano) -> str:
    """"antes: 2 · papel segue com 3 (plano)": o que vale hoje na demo e no
    papel, para quem vai mexer no campo (o editor da Operação e a ficha)."""
    if proprio is not None:
        return f"antes: {proprio} · papel segue com {plano or '—'} (plano)"
    return f"hoje: os do plano ({plano or '—'}) · o papel segue com eles"


def custo_stop_texto(contratos, custo: dict | None):
    """"Um stop com 3 contratos = R$ 180 = 36% do limite do dia." —
    `custo` é o de `core.ao_vivo.custo_de_um_stop`."""
    c = custo or {}
    if c.get("reais") is None:
        return html.Span("Custo de um stop desconhecido: o plano usa stop por "
                         "ATR e o papel ainda não operou com ele.", className="mut")
    partes = [f"Um stop com {contratos} "
              f"{'contrato' if contratos == 1 else 'contratos'} = ",
              html.B(_reais(c["reais"]))]
    if c.get("pct_limite") is not None:
        pct = c["pct_limite"]
        partes += [" = ", html.B(f"{_decimal(pct, 0) if pct >= 10 else num(pct, 1)}%"),
                   " do limite do dia."]
        if pct > 100:
            partes += [html.Br(), html.Span(
                "Atenção: um stop sozinho passa do limite do dia — a trava "
                "barraria a entrada. Dá para salvar, mas reveja.",
                className="aviso")]
    else:
        partes.append(" (conta demo sem limite cadastrado).")
    return html.Span(partes)


def editor_contratos() -> html.Div:
    """O popover do ✎ dos cartões, fixo no layout (um só para todas as
    variantes): o callback mostra, preenche e esconde."""
    return html.Div([
        html.H4("Contratos na demo", id="av-op-ord-ctr-titulo",
                className="ord-pop-t"),
        html.Div([
            # debounce: a prévia (que lê o banco) roda ao sair do campo
            # ou no Enter, não a cada tecla
            dcc.Input(id="av-op-ord-ctr-valor", type="text", inputMode="numeric",
                      debounce=True, placeholder="plano",
                      className="ord-pop-inp", autoComplete="off"),
            html.Span(id="av-op-ord-ctr-antes", className="mut"),
        ], className="ord-pop-linha"),
        html.Div(id="av-op-ord-ctr-custo", className="ord-pop-custo"),
        html.P("A mudança vale a partir da próxima operação. Vazio = os "
               "contratos do plano.", className="ord-pop-nota"),
        html.P(id="av-op-ord-ctr-erro", className="ord-pop-erro"),
        html.Div([
            html.Button("Cancelar", id="av-op-ord-ctr-cancelar", n_clicks=0,
                        className="btn-ghost av-btn-sec"),
            html.Button("Salvar", id="av-op-ord-ctr-salvar", n_clicks=0,
                        className="btn-ghost av-btn-principal"),
        ], className="ord-pop-botoes"),
    ], id="av-op-ord-ctr-pop", className="ord-pop", style={"display": "none"})

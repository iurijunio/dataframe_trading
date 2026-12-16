"""Operação: the Esperado × Papel × Demo × Real table."""
from __future__ import annotations

from datetime import date

from dash import html

from .. import ordens_panel as OR
from ..cartao import inteiro, num, pct

from .base import _etiqueta, _rotulo, _rs

# lines that only an account has: paper and expected send no orders
_SO_CONTA = ("mesmo_minuto", "derrapagem_extra", "atraso_ms", "rejeitadas",
             "perdidas", "chamados")


def _fator(v):
    if v is None:
        return "—"
    if v == float("inf"):
        return "sem perdas"
    return num(v, 2)


def _atraso(ms) -> str:
    return f"{inteiro(int(round(ms)))} ms" if ms < 1000 else f"{num(ms / 1000, 1)} s"


def _contagem(v) -> str:
    return inteiro(int(v))


# (label, key, format, (?) text); a (label,) tuple opens a group
LINHAS = (
    ("Tamanho",),
    ("Contratos por operação", "contratos_por_operacao", lambda v: num(v, 1),
     "Média de contratos. O resto da tabela compara por contrato. Bom: iguais "
     "aos do plano. Ruim: conta acima do plano."),
    ("Resultado por contrato",),
    ("Operações", "n", _contagem,
     "Operações fechadas. Menos de 30 ainda diz pouco."),
    ("Resultado médio por contrato", "resultado_por_contrato", lambda v: _rs(v, 2),
     "Por operação e por contrato, já sem os custos do plano. Bom: perto do "
     "esperado. Ruim: bem abaixo por muitos pregões."),
    ("Pontos por operação", "pontos_por_operacao",
     lambda v: ("+" if v > 0 else "") + num(v, 0),
     "Bom: perto do esperado ou acima. Ruim: negativo, ou menos da metade do "
     "esperado depois de 30 operações."),
    ("Fator de lucro", "fator_lucro", _fator,
     "Ganhos ÷ perdas. Bom: igual ou acima do esperado. Atenção: 80% a 100% "
     "dele. Ruim: abaixo de 80% (ou de 1)."),
    ("Acerto", "acerto", lambda v: pct(v * 100, 0),
     "Ganhadoras ÷ total. Bom: igual ou acima do esperado. Atenção: 80% a "
     "100% dele. Ruim: abaixo de 80% depois de 30 operações."),
    ("Resultado total", "total", lambda v: _rs(v, 2),
     "Soma com o tamanho real de cada operação, só fechadas."),
    ("Execução",),
    ("Sinal no mesmo minuto", "mesmo_minuto", lambda v: pct(v * 100, 0),
     "Entradas no minuto do sinal. Bom: 95% ou mais. Atenção: 80% a 95%. "
     "Ruim: abaixo de 80%."),
    ("Derrapagem média", "derrapagem_extra",
     lambda v: ("+" if round(v, 1) > 0 else "") + OR._decimal(v) + " tick",
     "Ticks por ponta além do papel; negativo = melhor. Bom: até 1. Atenção: "
     "1 a 2. Ruim: acima de 2."),
    ("Atraso médio da ordem", "atraso_ms", _atraso,
     "Do envio à execução. Bom: até 300 ms. Atenção: até 1 s. Ruim: acima."),
    ("Entradas perdidas", "perdidas", _contagem,
     "O papel entrou e a conta não. Bom: zero. Atenção: até 2. Ruim: mais."),
    ("Ordens rejeitadas", "rejeitadas", _contagem,
     "Recusas da corretora, cada uma conta. Bom: zero. Atenção: até 2. Ruim: "
     "mais de 2."),
    ("Chamados", "chamados", _contagem,
     "Vezes que a automação pediu você. Bom: zero. Atenção: até 2. Ruim: mais."),
)


def _tom(chave: str, m: dict | None, esp: dict | None) -> str | None:
    """bom | atencao | ruim, by the ranges written in each line's (?)."""
    v = (m or {}).get(chave)
    if v is None:
        return None
    if chave == "mesmo_minuto":
        return "bom" if v >= .95 else "atencao" if v >= .80 else "ruim"
    if chave == "derrapagem_extra":
        return "bom" if v <= 1 else "atencao" if v <= 2 else "ruim"
    if chave == "atraso_ms":
        return "bom" if v <= 300 else "atencao" if v <= 1000 else "ruim"
    if chave in ("rejeitadas", "perdidas", "chamados"):
        return "bom" if v == 0 else "atencao" if v <= 2 else "ruim"
    ref = (esp or {}).get(chave) if chave in ("fator_lucro", "acerto") else None
    if ref is None:
        return None
    return "bom" if v >= ref else "atencao" if v >= 0.8 * ref else "ruim"


_TOM_ETIQUETA = {"bom": ("bom", "verde"), "atencao": ("atenção", "ambar"),
                 "ruim": ("ruim", "rosa")}


def _texto(m, chave, fmt, conta) -> str:
    if m is None or chave in _SO_CONTA and not conta:
        return "—"
    # execution has numbers before the first operation closes
    if not m.get("n") and chave not in ("n", *_SO_CONTA):
        return "—"
    v = m.get(chave)
    return "—" if v is None else fmt(v)


def _linha(rot, chave, fmt, explica, cols):
    celulas = [html.Td(_rotulo(rot, explica), className="k")]
    for m, conta in zip(cols, (False, False, True, True)):
        texto = _texto(m, chave, fmt, conta)
        tom = _tom(chave, m, cols[0]) if conta and texto != "—" else None
        filhos = [texto, _etiqueta(*_TOM_ETIQUETA[tom])] if tom else texto
        celulas.append(html.Td(filhos,
                               className="n" + ("" if texto != "—" else " mut")))
    return html.Tr(celulas)


def _diferencas(sit: dict) -> str:
    return "; ".join(
        f"{d.get('nome')} · "
        + (f"{d['dia']:%d/%m}" if isinstance(d.get("dia"), date)
           else str(d.get("dia"))) + f" ({d.get('n')})"
        for d in sit.get("lista") or [])


def selo_backtest(sit: dict | None):
    """Short mark of "paper = backtest"; the detail stays in the (?)."""
    s = sit or {}
    if not s.get("pregoes"):
        return "—"
    if s.get("ok"):
        return _etiqueta(f"✓ {s['pregoes']} "
                         f"{'pregão' if s['pregoes'] == 1 else 'pregões'}", "verde")
    n = int(s.get("diferencas") or 0) or len(s.get("lista") or [])
    return _etiqueta(f"{n} {'diferença' if n == 1 else 'diferenças'}", "rosa",
                     _diferencas(s) or None)


def _linha_backtest(sit: dict | None):
    explica = ("Toda manhã o backtest refaz os pregões do papel. Bom: ✓. Ruim: "
               "qualquer diferença impede a variante de subir de fase.")
    vazio = html.Td("—", className="n mut")
    return html.Tr([html.Td(_rotulo("Igual ao backtest", explica), className="k"),
                    vazio, html.Td(selo_backtest(sit), className="n"),
                    html.Td("—", className="n mut"),
                    html.Td("—", className="n mut")])


def tabela_comparativo(c: dict, backtest: dict | None = None):
    """Expected (WFA) × paper × demo × real, per contract."""
    cols = [c.get("esperado_wfa"), c.get("papel"), c.get("demo"), c.get("real")]
    corpo = [html.Tr(html.Td(l[0], colSpan=5), className="op-cmp-grupo")
             if len(l) == 1 else _linha(*l, cols) for l in LINHAS]
    corpo.append(_linha_backtest(backtest))
    cab = html.Tr([html.Th(""), html.Th("Esperado (WFA)", className="n c-esp"),
                   html.Th("Papel", className="n c-pap"),
                   html.Th("Demo", className="n c-dem"),
                   html.Th("Real", className="n c-rea")])
    return html.Div(html.Table([html.Thead(cab), html.Tbody(corpo)],
                               className="op-tabela op-cmp"),
                    className="op-cmp-wrap")

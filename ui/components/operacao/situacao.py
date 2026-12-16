"""Operação: faixa de situação e alertas."""
from __future__ import annotations

from datetime import datetime

from dash import html

from .. import pregao_panel as PP
from ..cartao import dica, inteiro, nome_curto, num, pct

from .base import _FAIXAS, _etiqueta, _rotulo, _rs
from .variantes import legenda


# --------------------------------------------------------------- situação
def _sep(texto="·"):
    return html.Span(texto, className="op-sep")


def _seg(filhos, explica=None, classe="", title=None):
    """Um trecho da linha do portfólio (rascunho v4: "WINZ26 · demo Clear ·
    R$ 10.000 · 2/2 operando"), sem rótulo de campo; o (?) logo depois."""
    kw = {"title": title} if title else {}
    return html.Span(list(filhos) + ([dica(explica)] if explica else []),
                     className=("op-seg " + classe).strip(), **kw)


def faixa_situacao(estado: dict | None, agora: datetime) -> list:
    """A captura (mesma `situacao` do Pregão) e o papel: quando foi
    calculado, se ficou para trás, se falhou.

    Etiquetas na linha do cabeçalho, com o que fazer no (?): problema
    (rosa/âmbar) fica sempre à vista, só a frase de ação vai para o (?)."""
    sit = PP.situacao(estado, agora)
    papel = (estado or {}).get("papel") or {}
    em = PP._data(papel.get("calculado_em"))
    erros = papel.get("erros") or {}
    explica = ("Hora em que a captura calculou o papel pela última vez. Ela "
               "recalcula a cada candle novo de 1 minuto; a tela relê as "
               "operações só quando esse horário muda. Bom: no pregão, menos "
               "de 2 minutos atrás.")
    if em is None:
        valor = "—"
        explica += " Ainda não calculado desde que a captura abriu."
    elif em.date() == agora.date():
        valor = f"{em:%H:%M:%S}"
    else:
        valor = f"{em:%d/%m %H:%M}"
    # o "papel HH:MM:SS" fecha a linha do portfólio; as etiquetas de
    # problema vêm depois dele
    out = [_sep(), _seg([f"papel {valor}"], explica, "op-seg-papel")]
    if sit["tom"] in ("rosa", "ambar"):
        texto = sit["texto"]
        if not sit["ativa"] and em:
            texto += f" — papel congelado em {em:%H:%M}"
        out.append(_etiqueta(texto, sit["tom"], sit["acao"]))
    elif not sit["pregao"]:
        out.append(_etiqueta("mercado fechado", "cinza",
                             "Fora do horário do pregão: a tela mostra o "
                             "último pregão calculado."))
    if erros.get("calculo"):
        out.append(_etiqueta("papel de hoje não foi calculado", "rosa",
                             "Falhou na última volta da captura; ela tenta de "
                             f"novo no próximo candle. Erro: {erros['calculo']}"))
    if erros.get("conferencia"):
        out.append(_etiqueta("conferência do papel falhou", "ambar",
                             "A captura tenta de novo na próxima janela de "
                             f"conferência. Erro: {erros['conferencia']}"))
    if papel.get("pendente"):
        out.append(_etiqueta("papel atrasado: banco ocupado", "ambar",
                             "Uma mineração está gravando no banco; o papel é "
                             "refeito na próxima volta da captura."))
    return out


_TIPO_ALERTA = {"mesmo_assim": ("gravado mesmo assim", "ambar"),
                "pulado": ("pregão pulado", "rosa"),
                "interrompido": ("interrompido", "rosa"),
                "nao_conferido": ("não conferido", "ambar"),
                "falha": ("falha no cálculo", "rosa"),
                "divergencia": ("candles mudaram", "ambar")}


def lista_alertas(alertas: list[dict], nomes: dict | None = None) -> list:
    """Os alertas do papel como linhas em destaque (âmbar ou rosa) no topo
    da tabela do Diário: Hora | Variante | O que aconteceu, as mesmas
    colunas das linhas do diário logo abaixo. Sem alerta, nada."""
    nomes = nomes or {}
    out = []
    for a in alertas or []:
        rot, tom = _TIPO_ALERTA.get(a.get("tipo"), ("atenção", "ambar"))
        nome = nomes.get(a.get("ligacao_id"))
        texto = a.get("texto") or ""
        # o core escreve "nome: ..." — o nome já está na coluna Variante
        if nome and texto.startswith(f"{nome}: "):
            texto = texto[len(nome) + 2:]
        quando = a.get("quando")
        hora = f"{quando:%H:%M:%S}" if isinstance(quando, datetime) else "—"
        quem = nome_curto(nome) if nome else "—"
        out.append(html.Div([
            html.Span(hora, className="ord-ev-h"),
            html.Span(quem, className="ord-ev-quem", title=nome or ""),
            html.Span([_etiqueta(rot, tom), " ", texto], className="ord-ev-t"),
        ], className=f"ord-ev op-alerta op-alerta-{tom}"))
    return out

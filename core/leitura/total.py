"""Leitura: total por ligação desde o plano em vigor."""
from __future__ import annotations

from datetime import date

from .base import _ligacoes
from .pregao import _plano_do_dia, _pregao
from .comparativo import _metricas
from .conta import liquido_fechada, operacoes_do_plano


def total_por_ligacao(con, portfolio_id: int, dia: date,
                      origem: str = "demo") -> dict[int, dict]:
    """O total de cada variante na conta `origem`, no mesmo recorte da coluna
    Demo/Real do Esperado × Papel × Demo × Real: só fechadas, desde o plano em
    vigor, líquidas dos custos do plano. {ligacao_id: métricas}, com `total`,
    `acerto` e `n`. Variante sem operação fechada nesse recorte não aparece."""
    planos: dict[int, dict] = {}
    for l in _ligacoes(con, portfolio_id, dia):
        gravado = _pregao(con, l["ligacao_id"], dia)[0]
        p = _plano_do_dia(con, l["variante_id"], dia, gravado)
        if p is not None:
            planos[l["ligacao_id"]] = p
    linhas: dict[int, list] = {}
    for _d, o, p in operacoes_do_plano(con, portfolio_id, dia, planos, origem):
        liquido = liquido_fechada(o, p)
        if liquido is not None:
            linhas.setdefault(o["ligacao_id"], []).append(
                (liquido, float(o["contratos"] or 0), o["pontos"]))
    return {lig: _metricas(v) for lig, v in linhas.items()}

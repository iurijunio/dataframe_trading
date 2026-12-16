"""Leitura: what an account (demo or real) did since each plan in force."""
from __future__ import annotations

from datetime import date

from .comparativo import _como_data, _custo_por_contrato
from .demo_resumo import _pregoes_demo


def operacoes_do_plano(con, portfolio_id: int, dia: date,
                       planos: dict[int, dict], origem: str):
    """(session, operation, plan) of the account under the plan in force."""
    for d, parte in _pregoes_demo(con, portfolio_id, dia, origem):
        for o in parte[1]:
            p = planos.get(o["ligacao_id"])
            if p is None or o.get("plano_id") != int(p["plano_id"]):
                continue
            vale = _como_data(p.get("vale_a_partir"))
            if vale is not None and d < vale:
                continue
            yield d, o, p


def liquido_fechada(o: dict, plano: dict) -> float | None:
    """The closed operation net of the plan's costs; None while not closed."""
    if o["situacao"] != "fechada" or o["resultado"] is None:
        return None
    return o["resultado"] - _custo_por_contrato(plano) * float(o["contratos"] or 0)


def _fator(ligacao: dict, plano: dict, origem: str) -> float:
    """Account contracts over plan contracts: the expectation follows them."""
    do_plano = float(plano.get("contratos") or 1)
    return float(ligacao.get(f"contratos_{origem}") or do_plano) / do_plano


def _desde(trilha: dict, tentou: set, valores: dict, fator: float) -> dict:
    """The paper track from the account's first session, ruler back to zero.

    The expectation does not walk on a session where paper traded and the
    account did not even try (sending off, variant back on paper): that gap is
    not execution. An account day paper did not keep stays in, so the curve
    ends where the account's total does.
    """
    inicio = min(tentou)
    papel = dict(zip(trilha["dias"], zip(trilha["regua"], trilha["valores"])))
    dias, regua, andado, anterior = [], [], 0.0, 0.0
    for d in sorted(set(papel) | tentou):
        marca, resultado = papel.get(d, (anterior, 0.0))
        if d >= inicio:
            if d in tentou or not resultado:
                andado += marca - anterior
            dias.append(d)
            regua.append(andado)
        anterior = marca
    return {"exp": trilha["exp"], "dias": dias, "regua": regua,
            "valores": [valores.get(d, 0.0) for d in dias], "fator": fator}


def trilhas_da_conta(con, portfolio_id: int, ligacoes: list[dict],
                     planos: dict[int, dict], trilhas: dict[int, dict],
                     dia: date, origem: str) -> list[dict]:
    """One track per variant that already tried to trade on the account."""
    tentou: dict[int, set] = {}
    valores: dict[int, dict] = {}
    for d, o, p in operacoes_do_plano(con, portfolio_id, dia, planos, origem):
        lig = o["ligacao_id"]
        if o["situacao"] == "seria_enviada":
            continue
        tentou.setdefault(lig, set()).add(d)
        liquido = liquido_fechada(o, p)
        if liquido is not None:
            por_dia = valores.setdefault(lig, {})
            por_dia[d] = por_dia.get(d, 0.0) + liquido
    return [_desde(trilhas[l["ligacao_id"]], tentou[l["ligacao_id"]],
                   valores.get(l["ligacao_id"], {}),
                   _fator(l, planos[l["ligacao_id"]], origem))
            for l in ligacoes if l["ligacao_id"] in tentou]

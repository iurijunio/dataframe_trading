"""Leitura: curva do papel contra o esperado do backtest."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from .. import papel as _papel

from .base import _ABERTURA, _PREGOES_QUE_CONTAM, _hoje, _ligacoes, _limites
from .conta import trilhas_da_conta
from .faixa import combine
from .interpolacao import _faixa, _interp
from .pregao import _desde_o_plano, _plano_do_dia, _pregao


def _serie(con, ligacao_id: int, plano: dict | None,
           ate: date) -> list[tuple[date, float]]:
    """(dia, resultado que conta) de cada pregão do plano em vigor."""
    if plano is None:
        return []
    filtro, args = _desde_o_plano(plano)
    dias = [r[0] for r in con.execute(
        "SELECT dia FROM papel_pregoes WHERE ligacao_id = ? AND dia <= ? "
        f"AND status IN {_PREGOES_QUE_CONTAM} AND {filtro} ORDER BY dia",
        [ligacao_id, ate, *args]).fetchall()]
    soma = dict(con.execute(
        "SELECT dia, sum(liquido) FROM papel_operacoes WHERE ligacao_id = ? "
        f"AND conta AND dia <= ? AND {filtro} GROUP BY dia",
        [ligacao_id, ate, *args]).fetchall())
    return [(d, float(soma.get(d) or 0.0)) for d in dias]


def _regua(con, ligacao_id: int, portfolio_id: int, plano: dict,
           dias: list[date], hoje: date,
           symbol: str = _papel.SIMBOLO) -> list[float]:
    """Quantos pregões a expectativa andou até cada dia da série.

    Só anda no pregão em que a variante esteve ligada (pelo menos 1 minuto
    dentro do pregão, pelos MESMOS trechos do diário que marcaram o `conta`
    das operações): desligada, ela não operou, e cobrar dela o resultado
    esperado do dia faria a curva parecer abaixo da faixa sem motivo. O
    pregão de hoje conta pela fração já andada (09:00 → fechamento do
    perfil, até o último candle gravado), não por um dia cheio.
    """
    fechamento = _papel.perfil_do_plano(plano)[1].fechamento
    hh, mm = (int(x) for x in fechamento.split(":"))
    periodos = _papel.periodos_ligados_dias(con, ligacao_id, portfolio_id,
                                            dias)
    out, n = [], 0.0
    for d in dias:
        s0 = datetime.combine(d, _ABERTURA)
        s1 = datetime.combine(d, time(hh, mm))
        fim, peso = s1, 1.0
        if d >= hoje:
            ini_d, fim_d = _limites(d)
            r = con.execute("SELECT max(ts) FROM bars_m1 WHERE symbol = ? "
                            "AND ts >= ? AND ts < ?",
                            [symbol, ini_d, fim_d]).fetchone()
            # o relógio do PC atrasa: o andamento do pregão é o do dado
            fim = min(s1, r[0] + timedelta(minutes=1)) if r and r[0] else s0
            total = (s1 - s0).total_seconds()
            peso = (min(max((fim - s0).total_seconds() / total, 0.0), 1.0)
                    if total > 0 else 0.0)
        ligado = sum(max((min(b, fim) - max(a, s0)).total_seconds(), 0)
                     for a, b in periodos.get(d, []))
        if ligado >= 60:
            n += peso
        out.append(n)
    return out


def _planos(con, ligs: list[dict], dia: date) -> dict[int, dict]:
    out = {}
    for l in ligs:
        gravado = _pregao(con, l["ligacao_id"], dia)[0]
        p = _plano_do_dia(con, l["variante_id"], dia, gravado)
        if p is not None:
            out[l["ligacao_id"]] = p
    return out


def _trilha(con, ligacao_id: int, portfolio_id: int, plano: dict | None,
            dia: date, hoje: date) -> dict:
    """One variant on paper since its plan: sessions, results and ruler."""
    serie = _serie(con, ligacao_id, plano, dia)
    dias = [d for d, _ in serie]
    regua = (_regua(con, ligacao_id, portfolio_id, plano, dias, hoje)
             if plano else [])
    return {"exp": (plano or {}).get("expectativa") or {}, "dias": dias,
            "regua": regua, "valores": [v for _, v in serie], "fator": 1.0}


def curva_vs_esperado(con, portfolio_id: int, ligacao_id: int | None = None,
                      *, dia: date | None = None, hoje: date | None = None,
                      origem: str = "papel") -> dict:
    """Accumulated result since the plan in force against what it promised:
    on paper, or on the `origem` account ("demo"/"real") with the expectation
    scaled to the account's contracts.

    `dia` is the session the screen shows (default `hoje`): before the open it
    shows yesterday's, and the curve must be that day's, with that day's plan.
    `hoje` only decides whether the last session counts whole or in part.
    """
    hoje = _hoje(hoje)
    dia = dia or hoje
    ligs = _ligacoes(con, portfolio_id, dia)
    if ligacao_id is not None:
        ligs = [l for l in ligs if l["ligacao_id"] == ligacao_id]
        if not ligs:
            return {**combine([]), "aviso": "variante fora deste portfólio"}
    planos = _planos(con, ligs, dia)
    trilhas = {l["ligacao_id"]: _trilha(con, l["ligacao_id"], portfolio_id,
                                        planos.get(l["ligacao_id"]), dia, hoje)
               for l in ligs}
    if origem == "papel":
        return combine(list(trilhas.values()))
    return combine(trilhas_da_conta(con, portfolio_id, ligs, planos, trilhas,
                                    dia, origem))

"""Camada 4 - execucao. O que e do operador, nao da estrategia.

Tempo grafico, janela de entrada, horario de fechamento, gestao (stop e alvo),
protecoes, limites diarios, custos e dimensionamento. Identico para toda
estrategia, aplicado pelo motor.

Duas decisoes de desenho valem ser ditas:

TEMPO GRAFICO. A estrategia le barras do timeframe escolhido, mas a EXECUCAO
roda sempre em M1. Um sinal fechado numa barra de 5 minutos e conhecido no
minuto do fechamento dela e executa no minuto seguinte - que e o que um robo
de verdade faz, e nao esperar a abertura do proximo candle de 5 minutos.
Isso preserva a precisao intrabarra do stop mesmo operando em M15 ou H1.

STOP E ALVO SAO DA CAMADA 4. No MQL5 sao inputs como qualquer outro, mas
quanto arriscar e como proteger e decisao do operador, nao da matematica do
setup - do mesmo jeito que horario e custo. A estrategia pode sobrepor por
sinal quando quiser stop dinamico proprio.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numba import njit

from . import kernel as K
from .levels import (LevelContext, TechnicalRule, multiplier_target, on_open, override_level,
                     pct_level, technical_stop)

TIMEFRAMES = {"M1": 1, "M2": 2, "M3": 3, "M5": 5, "M7": 7, "M9": 9,
              "M10": 10, "M11": 11, "M13": 13, "M15": 15, "M17": 17,
              "M20": 20, "M30": 30, "H1": 60, "H2": 120, "H4": 240}


def _minutes(hhmm: str) -> int:
    h, m = str(hhmm).split(":")[:2]
    return int(h) * 60 + int(m)


# ---------------------------------------------------------------- perfil
@dataclass
class ExecutionProfile:
    timeframe: str = "M1"

    # janela
    entrada_inicio: str = "09:00"
    entrada_fim: str = "17:00"
    fechamento: str = "17:30"
    dias_semana: tuple[int, ...] = (1, 2, 3, 4, 5)
    direcao: str = "ambas"
    # horas sem ENTRADA nova ("13:00" = nada entra das 13:00 às 13:59).
    # Stop, alvo e fechamento da posicao aberta continuam agindo.
    sem_entrada1: str = ""
    sem_entrada2: str = ""
    sem_entrada3: str = ""

    # gestao: pontos fixos, multiplo de ATR, multiplicador do stop ou
    # porcentagem do preco de entrada
    alvo_tipo: str = "pontos"           # pontos | atr | multiplicador | percentual
    alvo_pontos: int = 600
    alvo_atr_periodo: int = 20
    alvo_atr_mult: float = 3.0
    alvo_razao: float = 2.0             # alvo / stop quando tipo = multiplicador
    alvo_pct: float = 1.0               # % do preco de entrada, tipo = percentual

    stop_tipo: str = "pontos"           # pontos | atr | percentual | tecnico
    stop_pontos: int = 300
    stop_atr_periodo: int = 20
    stop_atr_mult: float = 1.5
    stop_pct: float = 0.5               # % do preco de entrada, tipo = percentual
    stop_candles: int = 1               # tecnico: behind the last N candles
    stop_folga_pct: float = 0.0         # tecnico: % of those candles' range

    # filtro de mercado (ADX) - camada 4, vale para toda estrategia.
    # 0 em periodo OU limiar desliga o filtro por completo, e o zero ser
    # mineravel e o que deixa comparar ligado x desligado na mesma varredura.
    filtro_adx: str = "tendencia"   # tendencia | rango
    adx_periodo: int = 0            # 0 = desligado
    adx_limiar: int = 0             # 0 tambem desliga
    adx_filtro_di: int = 0          # tendencia: DI+ > DI- na compra
    adx_subindo: int = 0            # tendencia: adx[i] > adx[i-1]

    # protecoes, em % do alvo (0 = desligado) - como no robo MQL5
    breakeven_pct: float = 0.0
    step_gatilho_pct: float = 0.0
    step_distancia_pct: float = 0.0
    trailing_pontos: int = 0
    max_barras: int = 0

    # limites diarios
    limite_ganho_contrato: float = 0.0   # R$ por contrato, 0 = desligado
    limite_perda_contrato: float = 0.0   # R$ por contrato, valor positivo
    max_trades_dia: int = 0
    max_prejuizos_dia: int = 0

    # custos
    corretagem_por_contrato: float = 0.0
    emolumentos_por_contrato: float = 0.0
    slippage_ticks: int = 1

    # posicao
    modo_posicao: str = "contratos_fixos"
    contratos: int = 1
    risco_por_trade: float | None = None
    capital_inicial: float = 10_000.0

    # filtro de mineracao
    min_operacoes: int = 0

    @classmethod
    def from_config(cls, cfg: dict[str, Any]) -> "ExecutionProfile":
        plano = {}
        for bloco in cfg.values():
            if isinstance(bloco, dict):
                plano.update(bloco)
        campos = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in plano.items() if k in campos})

    def to_config(self) -> dict:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        d["dias_semana"] = list(self.dias_semana)
        return d


# ------------------------------------------------------------- timeframe
def resample(bars: dict, minutos: int):
    """Agrega M1 no timeframe pedido.

    Devolve as barras agregadas e, para cada barra M1, o indice da ultima
    barra do timeframe JA FECHADA naquele minuto (-1 antes da primeira).
    E esse mapa que impede look-ahead ao passar de M15 para M1.
    """
    ts = bars["ts"]
    dias = ts.astype("datetime64[D]").astype(np.int64)
    minuto = ts.astype("datetime64[m]").astype(np.int64) % 1440
    chave = dias * 10_000 + (minuto // minutos)

    inicio = np.flatnonzero(np.append(True, chave[1:] != chave[:-1]))
    fim = np.append(inicio[1:] - 1, len(chave) - 1)

    agregado = {
        "ts": ts[fim],
        "open": bars["open"][inicio],
        "high": np.maximum.reduceat(bars["high"], inicio),
        "low": np.minimum.reduceat(bars["low"], inicio),
        "close": bars["close"][fim],
        "tick_volume": np.add.reduceat(bars["tick_volume"], inicio),
    }
    # barra de tf k so e conhecida a partir do minuto fim[k]
    fechada = np.searchsorted(fim, np.arange(len(ts)), side="right") - 1
    return agregado, fechada, fim


def expand_signal(sinal: np.ndarray, fim: np.ndarray, n: int) -> np.ndarray:
    """Leva um sinal do timeframe da estrategia para o indice M1.

    O sinal da barra de tf k so existe no minuto em que ela FECHA, e o kernel
    executa na barra seguinte. Como as barras do timeframe sao contiguas, a
    barra seguinte ao fechamento de um candle de 15 minutos e a primeira do
    proximo candle de 15 - ou seja, ordem a mercado na abertura do candle
    novo, que e o comportamento de um robo de verdade.
    """
    out = np.zeros(n, dtype=np.bool_)
    out[fim] = sinal
    return out


def vela_do_nivel(fechada: np.ndarray) -> np.ndarray:
    """Para cada minuto, a vela de onde sai o stop/alvo de uma entrada nele.

    A ordem entra na ABERTURA do minuto: vale a ultima vela fechada ate o
    fim do minuto ANTERIOR. O `fechada` do proprio minuto nao serve: em M1
    ele e a barra da entrada, que so fecha depois dela, e acima de M1 da
    no mesmo quando a vela do timeframe tem um minuto so (dia com buraco
    no dado) - o ATR leria a maxima e a minima do minuto da entrada. O ADX
    nao passa por aqui: ele filtra o SINAL, na barra que fechou.
    """
    vela = np.empty_like(fechada)
    if len(vela):
        vela[0] = -1
        vela[1:] = fechada[:-1]
    return vela


@dataclass
class Preparado:
    """O que só depende do SINAL: tempo gráfico, parâmetros da estratégia e
    ativo. É a parte cara (agregar, calcular indicador), feita uma vez; janela,
    dias, direção, stop e alvo rodam por cima, muitas vezes (`executar`).

    `cache` guarda o relógio das barras e ATR/ADX por período, com limite: a
    busca automática passa milhares de perfis pelo mesmo Preparado. Não é
    seguro entre threads: um Preparado pertence a um processo (núcleo) só."""
    timeframe: str
    bars: dict
    sinais: Any
    bars_tf: dict
    fechada: np.ndarray
    inst_m: dict
    ficha: Any
    cache: dict = field(default_factory=dict)


def run_strategy(bars, estrategia, params, profile: "ExecutionProfile",
                 instrument: dict, vela_aberta: bool = False) -> "BacktestResult":
    """Caminho completo: agrega no timeframe, gera sinais, executa em M1.

    São as duas camadas em sequência — `preparar` (sinal) e `executar`
    (camada 4) —, e é por isso que a busca automática, que reaproveita o
    Preparado, dá o mesmo número que o backtest.

    `vela_aberta` é do papel ao vivo: a última barra M1 é de uma vela do
    timeframe que o relógio ainda não fechou. `resample` a daria por
    fechada naquela barra (é a última do dado), e o stop/alvo por ATR — ou
    o nível da estratégia — de uma entrada naquele minuto sairia da vela
    pela metade. No histórico inteiro a mesma barra enxerga a vela
    ANTERIOR; com a flag, ao vivo também. O sinal da vela parcial não muda
    nada: ele cai na última barra, e não há barra seguinte para executar.
    Hoje o stop/alvo já não depende da flag (`vela_do_nivel` lê o minuto
    anterior); ela segue valendo para o ADX daquela barra.
    """
    prep = preparar(bars, estrategia, params, profile.timeframe, instrument,
                    vela_aberta=vela_aberta)
    return executar(prep, profile)


def executar(prep: Preparado, profile: "ExecutionProfile") -> "BacktestResult":
    """A camada 4 sobre um sinal já preparado."""
    from core import ativo

    if profile.timeframe != prep.timeframe:
        raise ValueError(
            f"perfil em {profile.timeframe} sobre sinal preparado em {prep.timeframe}")
    perfil_m = ativo.perfil_para_motor(profile, prep.ficha)
    res = backtest(prep.bars, prep.sinais, perfil_m, prep.inst_m, prep.bars_tf,
                   prep.fechada, cache=prep.cache)
    res.profile = profile  # o perfil humano; o instrumento fica convertido
    return res


def preparar(bars, estrategia, params, timeframe: str, instrument: dict,
             vela_aberta: bool = False) -> Preparado:
    """Agrega no timeframe e gera os sinais, já levados ao índice M1."""
    from core import ativo
    from strategies.base import Signals

    # unico ponto de conversao: o que o operador digita (pontos, hora de
    # Nova York, preco em moeda) vira unidade guardada, sobre COPIAS
    f = ativo.ficha_do_instrumento(instrument)
    inst_m = ativo.instrumento_para_motor(instrument, f)
    params_m = ativo.params_para_motor(
        params, getattr(estrategia, "params_schema", {}), f)

    n = len(bars["open"])
    passo = TIMEFRAMES.get(timeframe, 1)
    if passo == 1:
        bars_tf, fechada, fim = bars, np.arange(n), np.arange(n)
        inicio = np.arange(n)
    else:
        bars_tf, fechada, fim = resample(bars, passo)
        if vela_aberta and n:
            fechada = fechada.copy()
            fechada[n - 1] -= 1
        # grupos contiguos: cada um comeca logo depois do fim do anterior
        inicio = np.concatenate(([0], fim[:-1] + 1)).astype(np.int64)

    # copia rasa (tambem em M1): o dict do chamador nunca ganha chaves
    bars_s = dict(bars_tf)
    bars_s["tick"] = int(inst_m.get("tick_size", 1)) or 1
    bars_s["abertura_min"] = f.abertura_min if f else None
    # minuto do dia do 1o M1 de cada barra: so quem tem abertura de referencia usa
    if bars_s["abertura_min"] is None:
        bars_s["inicio_min"] = None
    else:
        ts0 = np.asarray(bars["ts"] if passo == 1 else bars["ts"][inicio])
        if ts0.dtype == np.dtype("datetime64[ns]"):
            bars_s["inicio_min"] = (ts0.view(np.int64) // 60_000_000_000) % 1440
        else:
            bars_s["inicio_min"] = ts0.astype("datetime64[m]").astype(np.int64) % 1440

    s = estrategia.signals(bars_s, params_m)

    # o nivel da estrategia vai ao minuto em que a vela dele FECHA; o
    # backtest e que o empurra para a entrada seguinte (`levels.on_open`)
    def nivel(v):
        if np.isscalar(v):
            return v
        seguro = np.clip(fechada, 0, len(fim) - 1)
        cheio = np.asarray(v, dtype=np.int64)[seguro]
        cheio[fechada < 0] = 0
        return cheio

    sig = Signals(
        entry_long=expand_signal(s.entry_long, fim, n),
        entry_short=expand_signal(s.entry_short, fim, n),
        exit_long=expand_signal(s.exit_long, fim, n),
        exit_short=expand_signal(s.exit_short, fim, n),
        sl_points=nivel(s.sl_points),
        tp_points=nivel(s.tp_points),
        virar=bool(getattr(s, "virar", False)),
    )
    return Preparado(timeframe=timeframe, bars=bars, sinais=sig,
                     bars_tf=bars_tf, fechada=fechada, inst_m=inst_m, ficha=f)


_LIMITE_CACHE = 4   # ATR e ADX guardados por Preparado, de cada tipo


def _so_leitura(v):
    """O que vai para o cache vale para TODOS os perfis seguintes do mesmo
    Preparado: travado contra escrita, um `*=` futuro estoura na hora em vez
    de contaminar em silêncio o resultado do perfil seguinte."""
    for a in (v if isinstance(v, tuple) else (v,)):
        if isinstance(a, np.ndarray):
            a.flags.writeable = False
    return v


def _memo(cache: dict | None, chave: tuple, calcular):
    """Lembra `calcular()` em `cache[chave]`, no máximo `_LIMITE_CACHE` por
    tipo (o 1º elemento da chave), descartando o usado há mais tempo. Cada
    entrada tem o tamanho da série inteira: sem teto, 20 núcleos varrendo
    períodos de ATR estouram a memória."""
    if cache is None:
        return calcular()
    if chave in cache:
        v = cache.pop(chave)
        cache[chave] = v          # reinserir = marcar como usado agora
        return v
    v = _so_leitura(calcular())
    cache[chave] = v
    mesmos = [k for k in cache if k[0] == chave[0]]
    for k in mesmos[:-_LIMITE_CACHE]:
        del cache[k]
    return v


def atr(bars: dict, periodo: int) -> np.ndarray:
    """ATR classico: media simples do True Range, como o iATR do MT5."""
    h, l, c = bars["high"], bars["low"], bars["close"]
    prev = np.concatenate(([c[0]], c[:-1]))
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    out = np.full(len(tr), np.nan)
    if periodo <= 0 or len(tr) < periodo:
        return out
    soma = np.cumsum(np.insert(tr.astype(np.float64), 0, 0.0))
    out[periodo - 1:] = (soma[periodo:] - soma[:-periodo]) / periodo
    return out


def adx(bars: dict, periodo: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """ADX de Wilder com DI+ e DI-, barra a barra: (adx, di_pos, di_neg).

    DI comeca na barra periodo-1 e o ADX em 2*periodo-2 (media das
    primeiras period DX); antes disso e NaN, que a mascara de entrada le
    como "fora da regua". So olha barras ja fechadas do proprio timeframe
    da estrategia - o mesmo dado que a estrategia viu, sem look-ahead.
    """
    n = int(periodo)
    m = len(bars["close"])
    if n < 1 or m < n:
        vazio = np.full(m, np.nan)
        return vazio, vazio.copy(), vazio.copy()
    return _adx_wilder(
        np.ascontiguousarray(bars["high"], dtype=np.float64),
        np.ascontiguousarray(bars["low"], dtype=np.float64),
        np.ascontiguousarray(bars["close"], dtype=np.float64),
        n,
    )


@njit(cache=True)
def _adx_wilder(h, l, c, n):
    m = len(c)
    tr = np.empty(m)
    pdm = np.empty(m)
    ndm = np.empty(m)
    tr[0] = h[0] - l[0]
    pdm[0] = 0.0
    ndm[0] = 0.0
    for i in range(1, m):
        up = h[i] - h[i - 1]
        dn = l[i - 1] - l[i]
        pdm[i] = up if (up > dn and up > 0.0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0.0) else 0.0
        pc = c[i - 1]
        tr[i] = max(h[i] - l[i], abs(h[i] - pc), abs(l[i] - pc))

    dip = np.full(m, np.nan)
    dim = np.full(m, np.nan)
    da = np.full(m, np.nan)
    if m < n:
        return da, dip, dim

    str_ = 0.0
    sp = 0.0
    sn = 0.0
    for i in range(n):
        str_ += tr[i]
        sp += pdm[i]
        sn += ndm[i]

    # suavizacao de Wilder: a media anterior menos 1/n dela, mais o valor
    # novo - igual a formula classica do ADX
    dx = np.zeros(m)
    for i in range(n - 1, m):
        if i > n - 1:
            str_ = str_ - str_ / n + tr[i]
            sp = sp - sp / n + pdm[i]
            sn = sn - sn / n + ndm[i]
        p = 100.0 * sp / str_ if str_ > 0.0 else 0.0
        q = 100.0 * sn / str_ if str_ > 0.0 else 0.0
        dip[i] = p
        dim[i] = q
        den = p + q
        dx[i] = 100.0 * abs(p - q) / den if den > 0.0 else 0.0

    if m >= 2 * n - 1:
        soma = 0.0
        for i in range(n - 1, 2 * n - 1):
            soma += dx[i]
        da[2 * n - 2] = soma / n
        for i in range(2 * n - 1, m):
            da[i] = (da[i - 1] * (n - 1) + dx[i]) / n
    return da, dip, dim


def _nivel(bars_tf, vela, tipo, pontos, periodo, mult, n_m1,
           cache: dict | None = None) -> np.ndarray:
    """Stop ou alvo em pontos, por barra M1 (`vela` = `vela_do_nivel`)."""
    if tipo == "pontos":
        return np.full(n_m1, max(0, int(pontos)), dtype=np.int64)
    p = int(periodo)
    valores = _memo(cache, ("atr", p), lambda: atr(bars_tf, p)) * float(mult)
    valores = np.nan_to_num(valores, nan=0.0)
    seguro = np.clip(vela, 0, len(valores) - 1)
    fora = vela < 0
    out = valores[seguro].astype(np.int64)
    out[fora] = 0
    return out


# ------------------------------------------------------------- sessao
@dataclass
class SessionArrays:
    in_entry_window: np.ndarray   # pode ENTRAR neste minuto (bloqueios aplicados)
    arm_window: np.ndarray        # janela sem os bloqueios: sinal pode nascer aqui
    is_close_time: np.ndarray
    day_id: np.ndarray


def relogio(ts: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(dia, minuto do dia, dia da semana ISO) de cada barra: a parte da
    sessão que não depende do perfil, e a mais cara de montar."""
    dias = ts.astype("datetime64[D]").astype(np.int64)
    minuto = ts.astype("datetime64[m]").astype(np.int64) % 1440
    dow_iso = ((dias + 3) % 7) + 1  # 1970-01-01 foi quinta
    return dias, minuto, dow_iso


def build_session_arrays(ts: np.ndarray, profile: ExecutionProfile,
                         rel: tuple | None = None) -> SessionArrays:
    """Janela de ENTRADA e horario de FECHAMENTO sao coisas diferentes.

    Entre o fim das entradas e o fechamento a posicao segue viva, mas nenhuma
    nova e aberta. O fechamento nao precisa de calendario de feriado: como
    nenhum pregao do historico fecha antes das 17:54, qualquer horario ate
    ali e sempre alcancado.

    `rel` = `relogio(ts)` já pronto (a busca automática o reaproveita).
    """
    dias, minuto, dow_iso = rel if rel is not None else relogio(ts)

    permitidos = np.zeros(8, dtype=bool)
    for d in profile.dias_semana:
        permitidos[int(d)] = True
    dia_ok = permitidos[dow_iso]

    ini, fim = _minutes(profile.entrada_inicio), _minutes(profile.entrada_fim)
    fech = _minutes(profile.fechamento)

    arm = (minuto >= ini) & (minuto <= fim) & dia_ok
    in_entry = arm.copy()

    # horas sem entrada: mascaram so a ENTRADA. O sinal pode nascer dentro
    # da hora bloqueada, desde que caia para fora (13:59 -> entra 14:00);
    # pendencia que executaria DENTRO da hora cai - o kernel so arma o sinal
    # se a barra seguinte estiver liberada.
    for b in (profile.sem_entrada1, profile.sem_entrada2,
              profile.sem_entrada3):
        if b:
            h = _minutes(b)
            in_entry &= ~((minuto >= h) & (minuto < h + 60))

    is_close = np.zeros(len(ts), dtype=bool)

    # a barra de fechamento e a PRIMEIRA do dia com minuto >= horario
    apos = np.flatnonzero(dia_ok & (minuto >= fech))
    dias_com_fechamento = np.empty(0, dtype=np.int64)
    if apos.size:
        d = dias[apos]
        primeira = np.flatnonzero(np.append(True, d[1:] != d[:-1]))
        is_close[apos[primeira]] = True
        dias_com_fechamento = d[primeira]

    # pregao que acabou antes do horario: a ultima barra dele faz o papel
    operaveis = np.flatnonzero(dia_ok)
    if operaveis.size:
        d = dias[operaveis]
        ultima = np.flatnonzero(np.append(d[1:] != d[:-1], True))
        alvo = operaveis[ultima]
        sem = ~np.isin(dias[alvo], dias_com_fechamento)
        is_close[alvo[sem]] = True

    return SessionArrays(in_entry, arm, is_close, dias)


# ------------------------------------------------------------ resultado
@dataclass
class BacktestResult:
    trades: dict[str, np.ndarray]
    n_trades: int
    ambiguous_bars: int
    bloqueios: int
    n_bars: int
    sl_at_entry: np.ndarray
    tp_at_entry: np.ndarray
    profile: ExecutionProfile
    instrument: dict = field(default_factory=dict)
    bars_tf: dict | None = None


def _per_side(fn, long_, short):
    """`fn` on each side's array; once when both sides share the array (every
    stop type but the technical one), so the kernel gets the same object."""
    out = fn(long_)
    return (out, out) if short is long_ else (out, fn(short))


def _stops(profile, ctx: LevelContext) -> tuple[np.ndarray, np.ndarray]:
    """(long, short) stop distances."""
    if profile.stop_tipo == "tecnico":
        rule = TechnicalRule(profile.stop_candles, profile.stop_folga_pct, ctx.tick, ctx.slippage)
        return technical_stop(ctx.bars_tf, ctx.vela, ctx.open_, rule)
    if profile.stop_tipo == "percentual":
        sl = pct_level(ctx.open_, profile.stop_pct, ctx.tick)
    else:
        sl = _nivel(ctx.bars_tf, ctx.vela, profile.stop_tipo, profile.stop_pontos,
                    profile.stop_atr_periodo, profile.stop_atr_mult, len(ctx.open_), ctx.cache)
    sl = np.maximum(sl, 0)  # a negative distance would skip the entry (kernel rule 9)
    return sl, sl


def _target(sl, profile, ctx: LevelContext) -> np.ndarray:
    """Target distance for one side's stop `sl`. The multiplier is the stop IN FORCE x ratio: stop 0 has nothing to multiply,
    and the kernel already reads target 0 as "no target"."""
    if profile.alvo_tipo == "multiplicador":
        return multiplier_target(sl, profile.alvo_razao, ctx.tick)
    if profile.alvo_tipo == "percentual":
        return pct_level(ctx.open_, profile.alvo_pct, ctx.tick)
    return _nivel(ctx.bars_tf, ctx.vela, profile.alvo_tipo, profile.alvo_pontos,
                  profile.alvo_atr_periodo, profile.alvo_atr_mult, len(ctx.open_), ctx.cache)


def _protections(tp, profile) -> tuple:
    """Breakeven, step trigger and step distance: % of the target -> points."""
    def pct(v):
        return (tp * (float(v) / 100.0)).astype(np.int64) if v else np.zeros(len(tp), np.int64)
    return (pct(profile.breakeven_pct), pct(profile.step_gatilho_pct),
            pct(profile.step_distancia_pct))


def _at_entry(trades, long_, short) -> np.ndarray:
    """The distance each trade froze at entry, from its own side's array."""
    ei = trades["entry_i"]
    return np.where(trades["side"] == 1, long_[ei], short[ei]).astype(np.int64)


def backtest(bars, signals, profile: ExecutionProfile, instrument: dict,
             bars_tf=None, fechada=None, cache: dict | None = None) -> BacktestResult:
    """`cache` (o do `Preparado`) guarda o que não depende do perfil: o
    relógio das barras e ATR/ADX por período. Nada guardado ali é escrito
    depois — o kernel só escreve nos arrays de saída."""
    n = len(bars["open"])
    rel = None
    if cache is not None:
        rel = cache.get(("relogio",))
        if rel is None:
            rel = cache[("relogio",)] = _so_leitura(relogio(bars["ts"]))
    sess = build_session_arrays(bars["ts"], profile, rel)

    if bars_tf is None:
        passo = TIMEFRAMES.get(profile.timeframe, 1)
        if passo == 1:
            bars_tf, fechada = bars, np.arange(n)
        else:
            bars_tf, fechada, _ = resample(bars, passo)
    vela = vela_do_nivel(fechada)
    tick = int(instrument.get("tick_size", 1)) or 1

    slip = int(profile.slippage_ticks * tick)
    ctx = LevelContext(bars["open"], bars_tf, vela, tick, slip, cache)
    sl, sl_s = _stops(profile, ctx)
    sl, sl_s = _per_side(lambda x: override_level(x, on_open(signals.sl_points), n), sl, sl_s)
    tp, tp_s = _per_side(lambda x: override_level(_target(x, profile, ctx),
                                                  on_open(signals.tp_points), n), sl, sl_s)
    (be, step_t, step_d), (be_s, step_t_s, step_d_s) = _per_side(
        lambda x: _protections(x, profile), tp, tp_s)
    trail = np.full(n, max(0, int(profile.trailing_pontos)), dtype=np.int64)

    ponto = float(instrument.get("point_value", 1.0)) or 1.0
    stop_dia = -int(round(profile.limite_perda_contrato / ponto)) if profile.limite_perda_contrato else 0
    meta_dia = int(round(profile.limite_ganho_contrato / ponto)) if profile.limite_ganho_contrato else 0

    # regua de mercado (ADX): so corta ENTRADA, nunca saida nem stop.
    # 0 em periodo ou limiar = filtro morto, identico a nao ter filtro.
    # O ADX e calculado nas barras do timeframe que gerou o sinal (ou
    # proprio M1); fechada leva do minuto ao indice daquela barra, e NaN
    # do aquecimento cai como False. Os sinais do chamador nao sao
    # tocados: so uma copia local vai para o kernel.
    el, es = signals.entry_long, signals.entry_short
    # int() antes do teste: 0.5 passaria em `> 0` mas viraria periodo 0
    # dentro de adx(), e ai o filtro morto bloquearia tudo em silencio
    if (profile.filtro_adx in ("tendencia", "rango")
            and int(profile.adx_periodo or 0) > 0
            and int(profile.adx_limiar or 0) > 0):
        p_adx = int(profile.adx_periodo)
        va, dip, dim = _memo(cache, ("adx", p_adx), lambda: adx(bars_tf, p_adx))
        if profile.filtro_adx == "rango":
            # DI e "subindo" pedem direcao/aceleracao - quem procura rango
            # nao quer isso, entao valem so no modo tendencia
            base_tf = va < float(profile.adx_limiar)
            l_tf = s_tf = base_tf
        else:
            base_tf = va >= float(profile.adx_limiar)
            if profile.adx_subindo:
                anterior = np.empty_like(va)
                anterior[0] = np.nan
                anterior[1:] = va[:-1]
                base_tf = base_tf & (va > anterior)
            # o DI e POR LADO: compra quer DI+ acima de DI-, venda o contrario
            if profile.adx_filtro_di:
                l_tf = base_tf & (dip > dim)
                s_tf = base_tf & (dim > dip)
            else:
                l_tf = s_tf = base_tf

        def na_barra(tf):
            ok = np.zeros(n, dtype=bool)
            tem = fechada >= 0
            ok[tem] = tf[fechada[tem]]
            return ok

        el = el & na_barra(l_tf)
        es = es & na_barra(s_tf)

    out = K.allocate_outputs(n)

    n_trades, ambiguous, bloqueios = K.run(
        bars["open"], bars["high"], bars["low"], bars["close"],
        sess.in_entry_window, sess.arm_window, sess.is_close_time,
        sess.day_id,
        el, es,
        signals.exit_long, signals.exit_short,
        sl, tp, be, step_t, step_d, trail, sl_s, tp_s, be_s, step_t_s, step_d_s,
        profile.direcao in ("ambas", "compra"),
        profile.direcao in ("ambas", "venda"),
        bool(getattr(signals, "virar", False)),
        int(profile.max_trades_dia or 0), int(profile.max_prejuizos_dia or 0),
        stop_dia, meta_dia,
        int(profile.max_barras or 0), slip,
        out["entry_i"], out["exit_i"], out["side"], out["entry_px"],
        out["exit_px"], out["reason"], out["mae"], out["mfe"], out["points"],
        out["stop_fim"], out["alvo_fim"],
    )

    trades = {k: v[:n_trades].copy() for k, v in out.items()}
    trades["entry_ts"] = bars["ts"][trades["entry_i"]]
    trades["exit_ts"] = bars["ts"][trades["exit_i"]]
    trades["bars_held"] = trades["exit_i"] - trades["entry_i"]

    return BacktestResult(
        trades=trades, n_trades=n_trades, ambiguous_bars=int(ambiguous),
        bloqueios=int(bloqueios), n_bars=n,
        sl_at_entry=_at_entry(trades, sl, sl_s),
        tp_at_entry=_at_entry(trades, tp, tp_s),
        profile=profile, instrument=instrument, bars_tf=bars_tf,
    )


def prepare_bars(con, symbol: str, start=None, end=None) -> dict[str, np.ndarray]:
    where = ["symbol = ?"]
    args: list = [symbol]
    if start:
        where.append("ts >= ?")
        args.append(start)
    if end:
        where.append("ts <= ?")
        args.append(end)

    d = con.execute(
        f"SELECT ts, open, high, low, close, tick_volume, volume "
        f"FROM bars_m1 WHERE {' AND '.join(where)} ORDER BY ts",
        args,
    ).fetchnumpy()

    return {
        "ts": np.asarray(d["ts"], dtype="datetime64[ns]"),
        "open": np.ascontiguousarray(d["open"], dtype=np.int64),
        "high": np.ascontiguousarray(d["high"], dtype=np.int64),
        "low": np.ascontiguousarray(d["low"], dtype=np.int64),
        "close": np.ascontiguousarray(d["close"], dtype=np.int64),
        "tick_volume": np.ascontiguousarray(d["tick_volume"], dtype=np.int64),
        "volume": np.ascontiguousarray(d["volume"], dtype=np.int64),
    }

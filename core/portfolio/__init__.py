"""Portfólio: agrupar variantes de estratégia e medir correlação/risco.

O portfólio referencia só a VARIANTE, nunca plano/wfa/mineração
diretamente — "o que está ativo hoje" é sempre resolvido na hora via
variantes.plano_ativo, a mesma filosofia de "recalcula na hora" que o
WFA/Mineração já usa (core/wfa_runner.py:_span). Reotimizar uma variante
atualiza o portfólio sozinho, sem precisar mexer em nada aqui. Ver
docs/superpowers/specs/2026-09-23-portfolio-correlacao-design.md.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

import numpy as np

from .. import ativo as _ativo
from .. import db_manager as db
from .. import diario
from .. import plano as _plano
from .. import variantes as V

_MIN_DIAS_COMUNS = 20
_N_SIMULACOES = 2000
_PERCENTIL_RISCO = 10  # "so e ultrapassado em 10% dos cenarios" - ver spec §5.3


class MoedaMista(Exception):
    """Variantes de moedas diferentes no mesmo portfólio. Não é ValueError
    de propósito: os `except ValueError` da tela a engoliriam com a mensagem
    de valor inválido."""

    def __init__(self, moedas):
        codigos = sorted(moedas)
        simbolos = [_ativo.SIMBOLOS_MOEDA.get(c, c) for c in codigos]
        lista = ", ".join(simbolos[:-1]) + " e " + simbolos[-1]
        super().__init__(
            f"O portfólio mistura {lista}: variantes de moedas diferentes "
            f"não podem ficar no mesmo portfólio.")
        self.moedas = codigos


def _symbol_do_wfa(wfa_id: int | None) -> str | None:
    if wfa_id is None:
        return None
    with db.connect(read_only=True) as con:
        r = con.execute("SELECT symbol FROM wfa_runs WHERE wfa_id = ?",
                        [wfa_id]).fetchone()
    return r[0] if r else None


def _moeda_unica(symbols) -> str | None:
    """A moeda de um conjunto de ativos (None = sem plano, não conta);
    `None` se nenhum tem ativo; levanta MoedaMista se há mais de uma."""
    moedas = {_ativo.moeda_de(s) for s in symbols if s is not None}
    if len(moedas) > 1:
        raise MoedaMista(moedas)
    return next(iter(moedas), None)


def _moeda_dos_membros(ms: list[dict]) -> str | None:
    return _moeda_unica(m["symbol"] for m in ms if m["wfa_id"] is not None)


def moeda(portfolio_id: int) -> str | None:
    """A moeda dos membros com plano ativo (pelo ativo do walk-forward do
    plano). `None` se nenhum tem plano; MoedaMista se há mais de uma."""
    return _moeda_dos_membros(membros(portfolio_id))


def _symbol_da_variante(variante_id: int) -> str | None:
    ativo = V.plano_ativo(variante_id)
    return _symbol_do_wfa(ativo["wfa_id"]) if ativo else None


def criar(nome: str) -> int:
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("nome do portfólio não pode ser vazio")
    with db.connect_write() as con, db.transacao(con):
        pid = con.execute("SELECT nextval('seq_portfolio_id')").fetchone()[0]
        con.execute(
            "INSERT INTO portfolios (portfolio_id, nome, criado_em) "
            "VALUES (?,?,?)", [pid, nome, datetime.now()])
    return int(pid)


def listar() -> list[dict]:
    with db.connect(read_only=True) as con:
        rows = con.execute(
            "SELECT p.portfolio_id, p.nome, p.criado_em, p.capital, "
            "count(pm.ligacao_id), coalesce(p.ligado, false), "
            "p.conta_demo_id, p.conta_real_id "
            "FROM portfolios p "
            "LEFT JOIN portfolio_membros pm "
            "ON pm.portfolio_id = p.portfolio_id AND pm.removido_em IS NULL "
            "GROUP BY ALL ORDER BY p.nome"
        ).fetchall()
    return [{"portfolio_id": r[0], "nome": r[1], "criado_em": r[2],
             "capital": r[3], "n_membros": r[4], "ligado": bool(r[5]),
             "conta_demo_id": r[6], "conta_real_id": r[7]} for r in rows]


def definir_capital(portfolio_id: int, capital: float) -> None:
    """Capital da CONTA que roda o portfólio inteiro - independente do
    capital de cada plano individual (esse só dimensiona a posição
    daquela variante sozinha). É a partir dele que a curva combinada e
    as métricas do portfólio partem."""
    if capital is None or capital <= 0:
        raise ValueError("capital do portfólio precisa ser um valor positivo")
    with db.connect_write() as con, db.transacao(con):
        con.execute("UPDATE portfolios SET capital = ? WHERE portfolio_id = ?",
                    [float(capital), portfolio_id])


def adicionar_variante(portfolio_id: int, variante_id: int) -> int:
    """Entra ligada, no papel: papel não envia ordem, e começar ligada não
    faz a incubação perder dias. Já presente: não faz nada.

    Moeda diferente da dos membros: levanta MoedaMista e não grava. A moeda
    é lida ANTES de abrir a escrita - no DuckDB, uma leitura aberta dentro
    da escrita trava ~15 s e termina em RuntimeError."""
    with db.connect(read_only=True) as con:
        vids = [r[0] for r in con.execute(
            "SELECT variante_id FROM portfolio_membros WHERE portfolio_id = ? "
            "AND removido_em IS NULL", [portfolio_id]).fetchall()]
    if variante_id not in vids:
        _moeda_unica(_symbol_da_variante(v) for v in vids + [variante_id])
    with db.connect_write() as con, db.transacao(con):
        r = con.execute(
            "SELECT ligacao_id FROM portfolio_membros WHERE portfolio_id = ? "
            "AND variante_id = ? AND removido_em IS NULL",
            [portfolio_id, variante_id]).fetchone()
        if r:
            return int(r[0])
        agora = datetime.now()
        lig = con.execute("SELECT nextval('seq_ligacao_id')").fetchone()[0]
        con.execute(
            "INSERT INTO portfolio_membros (ligacao_id, portfolio_id, "
            "variante_id, adicionado_em, fase, fase_desde, ligada) "
            "VALUES (?,?,?,?,'papel',?,true)",
            [lig, portfolio_id, variante_id, agora, agora])
        diario.registrar(con, "membro_adicionado", "usuario",
                         portfolio_id=portfolio_id, ligacao_id=lig,
                         variante_id=variante_id, para="papel")
    return int(lig)


def remover_variante(portfolio_id: int, variante_id: int) -> None:
    """Remoção só marca: a ligação guarda a incubação e vai etiquetar
    ordens na parte 4. Com o portfólio ligado, recusa."""
    with db.connect_write() as con, db.transacao(con):
        ligado = con.execute("SELECT coalesce(ligado, false) FROM portfolios "
                             "WHERE portfolio_id = ?", [portfolio_id]).fetchone()
        r = con.execute(
            "SELECT ligacao_id, ligada FROM portfolio_membros "
            "WHERE portfolio_id = ? AND variante_id = ? AND removido_em IS NULL",
            [portfolio_id, variante_id]).fetchone()
        if r is None:
            return
        if ligado and ligado[0]:
            raise ValueError("desligue o portfólio antes de remover uma variante")
        lig, ligada = r
        agora = datetime.now()
        if ligada:
            con.execute("UPDATE portfolio_membros SET ligada = false, "
                        "desligada_por = 'usuario', desligada_em = ? "
                        "WHERE ligacao_id = ?", [agora, lig])
            diario.registrar(con, "membro_desligado", "usuario",
                             portfolio_id=portfolio_id, ligacao_id=lig,
                             variante_id=variante_id, motivo="removida")
        con.execute("UPDATE portfolio_membros SET removido_em = ? "
                    "WHERE ligacao_id = ?", [agora, lig])
        diario.registrar(con, "membro_removido", "usuario",
                         portfolio_id=portfolio_id, ligacao_id=lig,
                         variante_id=variante_id)


def membros(portfolio_id: int, hoje: date | None = None) -> list[dict]:
    """Os membros do portfólio. `wfa_id` sai do plano ATIVO (o mais novo, que
    a análise usa); a marca "gravado mesmo assim" sai do plano EM VIGOR
    hoje — é ele que opera, e um plano novo só vale no pregão seguinte."""
    with db.connect(read_only=True) as con:
        rows = con.execute(
            "SELECT ev.variante_id, ev.nome, ev.estrategia, pm.ligacao_id, "
            "pm.fase, pm.ligada "
            "FROM portfolio_membros pm "
            "JOIN estrategia_variantes ev ON ev.variante_id = pm.variante_id "
            "WHERE pm.portfolio_id = ? AND pm.removido_em IS NULL "
            "ORDER BY ev.nome", [portfolio_id]
        ).fetchall()
    out = []
    for vid, nome, estrategia, lig, fase, ligada in rows:
        ativo = V.plano_ativo(vid)
        vigor = V.plano_em_vigor(vid, hoje)
        out.append({
            "variante_id": vid, "nome": nome, "estrategia": estrategia,
            "ligacao_id": lig, "fase": fase, "ligada": bool(ligada),
            "wfa_id": ativo["wfa_id"] if ativo else None,
            "symbol": _symbol_do_wfa(ativo["wfa_id"]) if ativo else None,
            "sem_plano_ativo": ativo is None,
            **_plano.marca_mesmo_assim(vigor["plano_id"] if vigor else None),
        })
    return out


def _retornos_diarios(wfa_id: int) -> dict:
    with db.connect(read_only=True) as con:
        rows = con.execute(
            "SELECT exit_ts, liquido FROM wfa_trades WHERE wfa_id = ?",
            [wfa_id]).fetchall()
    diario: dict = defaultdict(float)
    for exit_ts, liquido in rows:
        diario[exit_ts.date()] += liquido
    return dict(diario)


def correlacao(portfolio_id: int) -> dict:
    ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    ativos = [m for m in ms if not m["sem_plano_ativo"]]
    avisos = [f"{m['nome']}: sem plano ativo" for m in ms if m["sem_plano_ativo"]]

    series = {m["nome"]: _retornos_diarios(m["wfa_id"]) for m in ativos}
    nomes = list(series)
    n = len(nomes)
    matriz = [[1.0 if i == j else None for j in range(n)] for i in range(n)]

    for i in range(n):
        for j in range(i + 1, n):
            a, b = series[nomes[i]], series[nomes[j]]
            comuns = sorted(set(a) & set(b))
            if len(comuns) < _MIN_DIAS_COMUNS:
                avisos.append(
                    f"{nomes[i]} × {nomes[j]}: período curto demais para correlação")
                continue
            xa = np.array([a[d] for d in comuns])
            xb = np.array([b[d] for d in comuns])
            if xa.std() == 0 or xb.std() == 0:
                # retorno constante no periodo (ex.: so um trade fechando
                # sempre o mesmo valor) - corrcoef daria 0/0 = nan, um
                # numero "real" mas sem sentido, silenciosamente
                avisos.append(
                    f"{nomes[i]} × {nomes[j]}: sem variação suficiente no "
                    f"período para correlação")
                continue
            r = float(np.corrcoef(xa, xb)[0, 1])
            matriz[i][j] = matriz[j][i] = r

    return {"variantes": nomes, "matriz": matriz,
            "risco_diario": _risco_diario(ativos), "avisos": avisos}


def _trades_para_risco(wfa_id: int) -> list[dict]:
    with db.connect(read_only=True) as con:
        symbol = con.execute(
            "SELECT symbol FROM wfa_runs WHERE wfa_id = ?", [wfa_id]
        ).fetchone()[0]
        r = con.execute(
            "SELECT point_value, price_decimals FROM instruments "
            "WHERE symbol = ?", [symbol]
        ).fetchone()
        # mesmo padrao de fallback ja usado em core/engine/execution.py -
        # sem cotacao cadastrada assume 1 unidade = 1 na moeda do ativo.
        # O mae vem na unidade guardada (preco x 10^price_decimals).
        ponto = (float(r[0]) / 10 ** int(r[1] or 0)
                 if r and r[0] else 1.0)
        rows = con.execute(
            "SELECT entry_ts, exit_ts, mae, contratos, liquido "
            "FROM wfa_trades WHERE wfa_id = ? ORDER BY entry_ts",
            [wfa_id]).fetchall()
    return [
        {"entry_ts": r[0], "exit_ts": r[1],
         "mae_reais": abs(r[2] or 0) * ponto * (r[3] or 1),
         "liquido": r[4] or 0.0}
        for r in rows if r[0] and r[1]
    ]


def _simular_pior_ponto(trades: list[dict], rng) -> float:
    # trade com entry_ts == exit_ts (fechamento na mesma barra) fica de
    # fora - caso raro; o liquido dele nao entra no risco do dia
    partes = []
    for t in trades:
        ini, fim = t["entry_ts"].timestamp(), t["exit_ts"].timestamp()
        if fim <= ini:
            continue
        t_mae = rng.uniform(ini, fim)
        partes.append((ini, t_mae, fim, -t["mae_reais"], t["liquido"]))
    if not partes:
        return 0.0

    def valor(p, inst):
        ini, t_mae, fim, fundo, liquido = p
        if inst < ini:
            return 0.0
        if inst >= fim:
            return liquido
        if inst <= t_mae:
            frac = (inst - ini) / (t_mae - ini) if t_mae > ini else 1.0
            return fundo * frac
        frac = (inst - t_mae) / (fim - t_mae) if fim > t_mae else 1.0
        return fundo + (liquido - fundo) * frac

    candidatos = [p[1] for p in partes]
    return min(sum(valor(p, inst) for p in partes) for inst in candidatos)


def _risco_diario(membros_ativos: list[dict]) -> dict | None:
    todos = []
    for m in membros_ativos:
        todos.extend(_trades_para_risco(m["wfa_id"]))
    if not todos:
        return None

    por_dia: dict = defaultdict(list)
    for t in todos:
        por_dia[t["entry_ts"].date()].append(t)

    rng = np.random.default_rng(0)
    piores_por_dia = {}
    for dia, trades in por_dia.items():
        if len(trades) < 2:
            continue
        amostras = [_simular_pior_ponto(trades, rng) for _ in range(_N_SIMULACOES)]
        piores_por_dia[dia] = float(np.percentile(amostras, _PERCENTIL_RISCO))

    if not piores_por_dia:
        return None
    pior_dia = min(piores_por_dia, key=piores_por_dia.get)
    return {"p90": piores_por_dia[pior_dia], "pior_dia": str(pior_dia)}


def _trades_liquido(wfa_id: int) -> list[tuple]:
    with db.connect(read_only=True) as con:
        return con.execute(
            "SELECT exit_ts, liquido, custo FROM wfa_trades "
            "WHERE wfa_id = ? ORDER BY exit_ts, n", [wfa_id]).fetchall()


def _capital_do_membro(m: dict) -> tuple[float | None, str | None]:
    """(capital, aviso) - aviso vem preenchido quando não há capital pra
    usar como ponto de partida (sem plano ativo, ou plano sem capital
    gravado)."""
    from .. import plano as PL

    if m["sem_plano_ativo"]:
        return None, f"{m['nome']}: sem plano ativo"
    ativo = V.plano_ativo(m["variante_id"])
    d = PL.detalhes(ativo["plano_id"]) if ativo else None
    capital = d["capital"] if d else None
    if capital is None:
        return None, f"{m['nome']}: sem capital gravado no plano"
    return capital, None


def _capital_do_portfolio(portfolio_id: int) -> float | None:
    with db.connect(read_only=True) as con:
        r = con.execute("SELECT capital FROM portfolios WHERE portfolio_id = ?",
                        [portfolio_id]).fetchone()
    return r[0] if r else None


def curvas(portfolio_id: int) -> dict:
    """Curva de capital de cada variante ativa, trade a trade, em R$, mais
    a curva COMBINADA do portfólio (todas as variantes intercaladas em
    ordem cronológica de fechamento, partindo do capital DO PORTFÓLIO -
    a mesma conta rodando as duas juntas, não a soma do capital de cada
    plano, que assumiria contas separadas por variante).

    Começa no capital inicial gravado no plano ativo de cada variante e
    acumula o `liquido` real dos trades OOS, na ordem em que fecharam -
    mesma leitura da curva do walk-forward, só que uma linha por membro
    do portfólio (mais uma linha extra, a combinada) em vez de uma
    janela só.
    """
    ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    avisos = []
    series = {}
    todos_trades = []  # (exit_ts, liquido) de TODAS as variantes, pra combinada

    for m in ms:
        capital, aviso = _capital_do_membro(m)
        if aviso:
            avisos.append(aviso)
            continue
        rows = _trades_liquido(m["wfa_id"])
        acumulado = capital
        pontos = []
        for ts, liquido, _custo in rows:
            acumulado += liquido or 0.0
            pontos.append({"ts": ts, "capital": acumulado})
            todos_trades.append((ts, liquido or 0.0))
        series[m["nome"]] = {"capital_inicial": capital, "pontos": pontos}

    combinada = None
    capital_portfolio = _capital_do_portfolio(portfolio_id)
    if todos_trades and capital_portfolio is None:
        avisos.append("defina o capital do portfólio para ver a curva combinada")
    elif todos_trades:
        todos_trades.sort(key=lambda t: t[0])
        acumulado = capital_portfolio
        pontos = []
        for ts, liquido in todos_trades:
            acumulado += liquido
            pontos.append({"ts": ts, "capital": acumulado})
        combinada = {"capital_inicial": capital_portfolio, "pontos": pontos}

    return {"series": series, "combinada": combinada, "avisos": avisos}


def _trades_combinados_ordenados(portfolio_id: int,
                                 ms: list[dict] | None = None) -> list[tuple]:
    """(exit_ts, liquido, custo) de TODAS as variantes ativas, na ordem
    cronológica REAL de fechamento - não "todos os trades de uma variante,
    depois todos da outra" (a ordem natural de iterar os membros), que
    mediria drawdown/Sharpe sobre um caminho que nunca existiu de verdade
    (achado real do usuário: "888,94 de drawdown, é isso mesmo?" - não
    era). Base compartilhada por `resumo()` e `simulacao_capital()`."""
    if ms is None:
        ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    todos_trades = []
    for m in ms:
        _capital, aviso = _capital_do_membro(m)
        if aviso:
            continue
        for ts, liq, cst in _trades_liquido(m["wfa_id"]):
            todos_trades.append((ts, liq or 0.0, cst or 0.0))
    todos_trades.sort(key=lambda t: t[0])
    return todos_trades


def resumo(portfolio_id: int) -> dict | None:
    """As métricas do portfólio como um todo (fator de recuperação, max
    drawdown, sharpe, profit factor...) - a mesma régua do Backtest e do
    Walk-Forward (`core.metrics.resumo`), aplicada na curva COMBINADA:
    todos os trades de todas as variantes ativas, juntos, a partir do
    capital DO PORTFÓLIO (não a soma do capital de cada plano).

    `None` quando não há trade nenhum pra medir, ou quando o capital do
    portfólio ainda não foi definido - sem ele, drawdown %, Sharpe etc.
    não têm uma base de verdade pra dividir."""
    from .. import metrics

    ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    capital_portfolio = _capital_do_portfolio(portfolio_id)
    if capital_portfolio is None:
        return None

    todos_trades = _trades_combinados_ordenados(portfolio_id, ms)
    if not todos_trades:
        return None
    saida_ts, liquido, custo = zip(*todos_trades)
    return metrics.resumo(liquido, custo, saida_ts, capital_portfolio)


def resumo_membros(portfolio_id: int) -> dict[str, dict]:
    """As mesmas métricas de `resumo()`, mas uma por VARIANTE isolada (com
    o capital do próprio plano dela) - pra comparar lado a lado com o
    portfólio combinado e ver se juntar as estratégias realmente compensa
    (achado real do usuário: "preciso comparar ao menos o DD de cada uma
    e do portfólio pra ver se compensa"). Só entram membros com plano
    ativo e pelo menos um trade OOS; os demais ficam de fora (mesmo
    critério de `curvas()`)."""
    from .. import metrics

    ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    out = {}
    for m in ms:
        capital, aviso = _capital_do_membro(m)
        if aviso:
            continue
        rows = _trades_liquido(m["wfa_id"])
        if not rows:
            continue
        saida_ts, liquido, custo = zip(*rows)
        out[m["nome"]] = {"capital_inicial": capital,
                          **metrics.resumo(liquido, custo, saida_ts, capital)}
    return out


_N_SIM_RUINA = 2000
_N_TRADES_MAX = 20_000
# grade decrescente de risco por trade testada pro "risco % recomendado" -
# o maior valor aqui que mantiver a ruina dentro do limite vence
_RISCOS_TESTADOS_PCT = (50.0, 40.0, 30.0, 25.0, 20.0, 15.0, 10.0,
                        7.0, 5.0, 3.0, 2.0, 1.0)


def simulacao_capital(portfolio_id: int, limiar_dd_pct: float = 40.0,
                      prob_max_pct: float = 10.0) -> dict | None:
    """Critério de Kelly e risco de ruína do portfólio COMBINADO - pra
    responder "esse conjunto de estratégias compensa, e com que risco?"
    (pedido real do usuário depois de ver a tela pela primeira vez).

    Kelly: fração ótima de capital a arriscar por trade, a partir do
    win_rate e do payoff já calculados em `resumo()` - f* = p - (1-p)/b.
    Também devolve meio-Kelly (metade da fração): Kelly cheio é agressivo
    demais pra qualquer curva real, é o meio-Kelly que a maioria usa.

    Risco de ruína: aqui "ruína" é o drawdown simulado passar de
    `limiar_dd_pct` do capital, NÃO o capital chegar a zero - na prática
    ninguém opera até zerar, para bem antes (escolha do usuário,
    29/09/2026). Reembaralha (bootstrap) os trades reais do portfólio
    combinado, convertidos em múltiplos de "1R" - a MESMA aposta de
    fração fixa que `simular_crescimento` usa (achado do usuário: os
    dois cartões pareciam discordar porque um simulava aposta de tamanho
    fixo em R$ e o outro, fração do capital - agora concordam).

    Sob fração fixa a probabilidade de ruína NÃO depende do capital
    inicial - tudo escala proporcional - só do risco % escolhido. Por
    isso, em vez de "capital recomendado", devolve `risco_recomendado_pct`:
    o maior risco testado (numa grade decrescente) que mantém a
    probabilidade de ruína em `prob_max_pct` ou menos - uma validação
    empírica do Kelly, tipicamente mais conservadora que a fórmula pura.

    `None` quando `resumo()` também seria `None` (sem trade ou sem
    capital do portfólio definido). Kelly E risco de ruína ficam
    indefinidos juntos quando não há nenhuma perda registrada (sem
    perda não dá pra medir "1R")."""
    m = resumo(portfolio_id)
    capital_atual = _capital_do_portfolio(portfolio_id)
    if m is None or capital_atual is None:
        return None

    p = m["win_rate"] / 100.0
    b = m["payoff"]
    # payoff=0.0 e um valor sentinela sobrecarregado: tanto "nenhuma perda
    # registrada ainda" (b indefinido, NAO zero de verdade) quanto "nenhum
    # ganho registrado" (aí sim, sem vantagem nenhuma) caem nele. Tratar
    # os dois como Kelly=0% escondia o primeiro caso - que é bom (edge
    # forte demais pra fórmula calcular), não neutro (achado do usuário:
    # "13% o quê? não ficou claro").
    kelly_indefinido = b == 0 and p > 0
    if kelly_indefinido:
        kelly_pct = None
    elif b == 0:
        kelly_pct = 0.0
    else:
        kelly_pct = max(p - (1 - p) / b, 0.0) * 100.0

    liquido = np.array([t[1] for t in _trades_combinados_ordenados(portfolio_id)])
    perdas = liquido[liquido < 0]
    if perdas.size == 0:
        return {
            "kelly_pct": kelly_pct,
            "kelly_meio_pct": None,
            "kelly_indefinido": kelly_indefinido,
            "capital_atual": capital_atual,
            "prob_ruina_meio_kelly_pct": None,
            "risco_recomendado_pct": None,
            "limiar_dd_pct": limiar_dd_pct,
            "prob_max_pct": prob_max_pct,
        }

    r_unidade = float(-perdas.mean())  # "1R" = perda média histórica
    r_multiplos = liquido / r_unidade
    n = r_multiplos.size
    rng = np.random.default_rng(0)

    def prob_ruina(risco_pct: float) -> float:
        f = risco_pct / 100.0
        amostras = rng.choice(r_multiplos, size=(_N_SIM_RUINA, n), replace=True)
        capital = np.ones(_N_SIM_RUINA)  # normalizado: sob fração fixa o
        pico = np.ones(_N_SIM_RUINA)     # capital inicial não muda o %
        pior_dd = np.zeros(_N_SIM_RUINA)
        for t in range(n):
            capital = np.maximum(capital + amostras[:, t] * capital * f, 0.0)
            pico = np.maximum(pico, capital)
            dd = np.divide(pico - capital, pico, out=np.zeros_like(pico),
                           where=pico > 0) * 100.0
            pior_dd = np.maximum(pior_dd, dd)
        return float((pior_dd > limiar_dd_pct).mean() * 100.0)

    # kelly_pct=0.0 e' "sem vantagem nenhuma" de verdade (ha' perda no
    # historico, mas nenhum ganho) - meio-Kelly seria 0% (nao aposte
    # nada), e simular ruina num risco% que nao e' Kelly nenhum, sob um
    # rotulo que diz "no meio-kelly", e' um numero que parece medido mas
    # nao mede o que o rotulo promete (achado da revisao).
    prob_meio_kelly = prob_ruina(kelly_pct / 2) if kelly_pct else None
    risco_recomendado = None
    for risco in _RISCOS_TESTADOS_PCT:
        if prob_ruina(risco) <= prob_max_pct:
            risco_recomendado = risco
            break

    return {
        "kelly_pct": kelly_pct,
        "kelly_meio_pct": None if kelly_pct is None else kelly_pct / 2,
        "kelly_indefinido": kelly_indefinido,
        "capital_atual": capital_atual,
        "prob_ruina_meio_kelly_pct": prob_meio_kelly,
        "risco_recomendado_pct": risco_recomendado,
        "limiar_dd_pct": limiar_dd_pct,
        "prob_max_pct": prob_max_pct,
    }


def simular_crescimento(portfolio_id: int, capital_inicial: float,
                        risco_pct: float, n_trades: int,
                        n_simulacoes: int = 2000) -> dict | None:
    """Projeta a curva de capital pra FRENTE, simulando `n_trades` trades
    futuros com o `risco_pct` escolhido pelo usuário - pedido real:
    "um gráfico que simule o aumento de capital de acordo com os dados
    que eu informar".

    A distribuição de resultados vem dos trades REAIS do portfólio
    combinado (a mesma base do risco de ruína), não de uma média
    abstrata: cada trade histórico vira um múltiplo de "1R" (liquido
    dividido pela perda média histórica, a mesma convenção de R-múltiplo
    da literatura de gestão de risco) e é reembaralhado (bootstrap) pra
    simular o futuro. Em cada trade simulado, o valor arriscado é
    `capital_do_momento * risco_pct` - o risco em R$ cresce e encolhe
    junto com o capital, a mesma composição que faz o critério de Kelly
    funcionar de verdade (rode com `risco_pct = kelly_pct` de
    `simulacao_capital()` pra ver o crescimento geométrico ótimo).

    `None` sem trade histórico nenhum, ou sem nenhuma perda registrada
    (sem perda não dá pra medir o tamanho de 1R - mesma situação do
    Kelly indefinido)."""
    # a moeda primeiro: um portfólio misto não tem conta nenhuma a fazer,
    # e a tela mostra isso em vez de "valor inválido"
    ms = membros(portfolio_id)
    _moeda_dos_membros(ms)
    if capital_inicial is None or capital_inicial <= 0:
        raise ValueError("capital inicial precisa ser positivo")
    if risco_pct is None or risco_pct <= 0:
        raise ValueError("risco por trade precisa ser positivo")
    if n_trades is None or n_trades <= 0:
        raise ValueError("número de trades precisa ser positivo")
    if n_trades > _N_TRADES_MAX:
        # sem teto, um numero digitado por engano (ex.: "1000000" em vez
        # de "100") aloca uma matriz de dezenas de GB em rng.choice e
        # trava o servidor inteiro (achado da revisao)
        raise ValueError(f"número de trades não pode passar de {_N_TRADES_MAX}")

    todos = _trades_combinados_ordenados(portfolio_id, ms)
    if not todos:
        return None
    liquido = np.array([t[1] for t in todos])
    perdas = liquido[liquido < 0]
    if perdas.size == 0:
        return None
    r_unidade = float(-perdas.mean())  # "1R" = perda média histórica
    r_multiplos = liquido / r_unidade

    rng = np.random.default_rng(0)
    amostras = rng.choice(r_multiplos, size=(n_simulacoes, n_trades), replace=True)

    f = risco_pct / 100.0
    trajetorias = np.empty((n_simulacoes, n_trades + 1))
    trajetorias[:, 0] = capital_inicial
    capital = np.full(n_simulacoes, capital_inicial, dtype=np.float64)
    for t in range(n_trades):
        capital = np.maximum(capital + amostras[:, t] * capital * f, 0.0)
        trajetorias[:, t + 1] = capital

    p10, p50, p90 = np.percentile(trajetorias, [10, 50, 90], axis=0)
    finais = trajetorias[:, -1]
    return {
        "p10": p10.tolist(),
        "p50": p50.tolist(),
        "p90": p90.tolist(),
        "capital_final_mediana": float(p50[-1]),
        "prob_dobrar_pct": float((finais >= capital_inicial * 2).mean() * 100.0),
        "prob_zerar_pct": float((finais <= 0.0).mean() * 100.0),
    }

"""Technical stop outside the engine: everything that reads `stop_tipo`.

Mining, WFA/plan, paper warm-up, demo/real checks, Automatic Search and the
sidebar must all know the "tecnico" type and its two fields.
"""

from __future__ import annotations

import json

import numpy as np

from core import optimizer, papel, tamanho
from core.busca import catalogo as busca_catalogo
from core.busca import grupos
from core.busca.espaco import Combinacao, Espaco
from core.engine import levels
from core.engine.execution import ExecutionProfile
from core.wfa_runner import CAMPOS_EXECUCAO_NOMES
from strategies import registry
from ui.cb_pesquisa import menu
from ui.components import catalogo, controls

FIELDS = ("stop_candles", "stop_folga_pct")


def _plan(**profile):
    return {"profile": {"stop_tipo": "tecnico", **profile}, "params": {}, "contratos": 1}


# ------------------------------------------------------------ plan and orders
def test_fields_travel_with_the_plan_and_the_wfa():
    for nome in FIELDS:
        assert nome in CAMPOS_EXECUCAO_NOMES
    plano = {"profile": {"stop_tipo": "tecnico"}, "contratos": 2,
             "params": {"stop_candles": 3, "stop_folga_pct": 10.0}}
    _, perfil = papel.perfil_do_plano(plano)
    assert (perfil.stop_tipo, perfil.stop_candles, perfil.stop_folga_pct) == ("tecnico", 3, 10.0)


def test_demo_and_real_see_a_stop_while_there_are_candles():
    assert levels.has_stop(papel.perfil_do_plano(_plan(stop_candles=1))[1])
    assert not levels.has_stop(papel.perfil_do_plano(_plan(stop_candles=0))[1])


def test_paper_warm_up_covers_the_candles():
    mod = registry.carregar("fechou_fora_dentro")
    curto = papel.pregoes_de_aquecimento(mod, {}, ExecutionProfile(
        timeframe="M15", stop_tipo="tecnico", stop_candles=1))
    longo = papel.pregoes_de_aquecimento(mod, {}, ExecutionProfile(
        timeframe="M15", stop_tipo="tecnico", stop_candles=200))
    assert longo > curto


def test_risk_sizing_in_points_does_not_guess_the_technical_distance():
    perfil = ExecutionProfile(stop_tipo="tecnico").to_config()
    assert tamanho.dia_ruim(perfil, 0.2) is None


# ------------------------------------------------------------ mining
def test_mining_prunes_the_fields_when_the_type_is_another():
    espaco = {"stop_candles": [1, 2, 3], "stop_folga_pct": [0, 10]}
    util = optimizer.espaco_util(espaco, {"stop_tipo": "pontos"})
    assert util == {"stop_candles": [1], "stop_folga_pct": [0]}
    util = optimizer.espaco_util(espaco, {"stop_tipo": "tecnico"})
    assert util == espaco


# ------------------------------------------------------------ automatic search
def _technical_space():
    faixas = {"stop": {"tipos": {"tecnico": {"on": True, "de": 0, "ate": 20, "passo": 10,
                                             "periodo": {"de": 1, "ate": 3, "passo": 1}}}}}
    return Espaco("fechou_fora_dentro", "WIN$N", fechamento="17:30", faixas=faixas)


def test_search_offers_the_type_off_by_default():
    assert busca_catalogo.STOP_TIPOS["tecnico"]["on"] is False
    assert set(FIELDS) <= busca_catalogo.JA_NA_BUSCA


def test_search_decodes_candles_and_folga_into_the_profile():
    esp = _technical_space()
    vistos = set()
    for x in np.random.default_rng(4).random((400, esp.n_genes)):
        c = esp.decodificar(x)
        assert c.stop_tipo == "tecnico"
        p = esp.perfil(c, ExecutionProfile().to_config())
        assert (p.stop_candles, p.stop_folga_pct) == (c.stop_candles, c.stop_valor)
        vistos.add((c.stop_candles, c.stop_valor))
        assert Combinacao.de_chave(c.chave()) == c
    assert vistos == {(n, f) for n in (1, 2, 3) for f in (0, 10, 20)}


def test_search_key_of_other_types_is_unchanged():
    c = Combinacao("M5", "09:00", "12:00", (1,), "ambas", "pontos", 300, "pontos", 600, ())
    assert "stop_candles" not in c.chave()


# ------------------------------------------------------------ sidebar
def test_sidebar_offers_the_type_with_its_fields():
    assert ("Stop técnico (N candles)", "tecnico") in catalogo.OPCOES["stop_tipo"]
    for nome in FIELDS:
        assert catalogo.CAMPOS[nome][3] == ("stop_tipo", "tecnico")
        assert nome in controls.CAMPOS_EXECUCAO


def test_sidebar_summary_names_the_candles_and_folga():
    texto = menu.resumo_gestao("tecnico", "pontos", 300, 600, 0, stop_tec=(2, 10))
    assert texto.startswith("stop técnico 2 candles + 10%")


def test_search_groups_technical_combinations_by_candles():
    esp = _technical_space()
    params = tuple(sorted({n: esp.params_vals[n][0] for n in esp.nomes_params}.items()))

    def combo(candles):
        return Combinacao("M5", "10:00", "11:30", (2, 3, 4), "compra", "tecnico", 10,
                          "pontos", 600, params, stop_candles=candles,
                          extras=esp.decodificar(np.zeros(esp.n_genes)).extras)

    assert grupos.parecidas(combo(1), combo(3), esp)          # 2 steps of the candles

    def linha(c, obj):
        return {"combo": c.chave(), "casa": json.dumps(list(esp.casa(c))), "objetivo": obj,
                "valida": True, "trades": 500, "lucro": obj, "pf": 1.2, "dd": 1.0, "fr": obj,
                "trades_hash": c.chave()}

    elites = [linha(combo(n), 5.0 - n / 10) for n in (1, 2, 3)]
    assert len(grupos.agrupar(elites, elites, esp)) == 1

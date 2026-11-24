"""Mine the region: the Scan must contain the niche champion exactly as the search measured it."""
import pytest
from dash import no_update

from core import db_manager, optimizer
from core.busca import banco, detalhe
from core.busca.espaco import Combinacao, Espaco
from core.engine.execution import ExecutionProfile
from strategies import registry
from ui.cb_busca import region
from ui.cb_pesquisa.base import SCHEMA_EXECUCAO
from ui.cb_pesquisa.combinacao import MENU_PERFIL, VAL_DO_PERFIL, perfil_do_menu


def _has_parquet():
    try:
        db_manager.read_bars_parquet("WIN$N", "2024-01-02", "2024-01-03")
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _has_parquet(), reason="no WIN Parquet")


def _with(c: Combinacao, **change) -> Combinacao:
    return Combinacao(**{**c.__dict__, **change})


def _extras(c: Combinacao, **change) -> tuple:
    return tuple(sorted({**dict(c.extras), **change}.items()))


def test_region_keeps_the_champion_window_and_closing(no_banco, monkeypatch):
    # members with a wider window and a later closing must not widen the Scan:
    # the window changes the trades, it is not a parameter the Scan sweeps
    bid, e = no_banco
    camp = Combinacao.de_chave(e["combo"])
    wider = _with(camp, ini="09:00" if camp.ini > "09:00" else camp.ini, fim="16:00",
                  extras=_extras(camp, fechamento="17:30"))
    champion = _with(camp, extras=_extras(camp, fechamento="17:00"))
    el = {**e, "combo": champion.chave()}
    monkeypatch.setattr(detalhe, "_elite", lambda _b, _c: el)
    monkeypatch.setattr(detalhe, "_membros",
                        lambda _b, _el: ([el, {**e, "combo": wider.chave()}], None))
    r = detalhe.regiao_para_varredura(bid, e["casa"])
    assert (r["entrada_inicio"], r["entrada_fim"]) == (champion.ini, champion.fim)
    assert r["perfil_extras"]["fechamento"] == "17:00"


def test_region_carries_the_search_walk_forward(no_banco):
    # the Scan's FR is measured before the holdout: same windows as the search
    bid, e = no_banco
    wf = banco.ler_busca(bid)["config"]["wf_config"]
    r = detalhe.regiao_para_varredura(bid, e["casa"])
    assert r["wf_config"] == wf and region.wf_of_region(r) == wf
    assert region.wf_outputs(r) == [wf[k] for _cid, k in region.WF_FIELDS]


def test_wf_outputs_are_untouched_without_a_region():
    assert region.wf_outputs(None) == [no_update] * len(region.WF_FIELDS)


def _scan_inputs(r: dict, cfg: dict) -> tuple[dict, dict]:
    """What the Scan reads after Mine the region: the menu by id and the
    ranges by field, built like `r_mineracao.minerar` (val + opt-on + opt)."""
    names = sorted(set(r["campos"]) | set(VAL_DO_PERFIL))
    ids_val = [{"p": p} for p in names]
    ids_opt = [{"p": p, "k": k} for p in names for k in ("de", "ate", "passo")]
    fields = region.ScanFields(ids_val, [None] * len(names), ids_val, [[]] * len(names),
                               ids_opt, [None] * len(ids_opt))
    val, on, opt, *rest = region.go_to_region(r, cfg, fields)
    menu = dict(zip([cid for cid, _p in MENU_PERFIL], rest[:len(MENU_PERFIL)]))
    ranges = {p: {"valor": v, "on": bool(o)} for p, v, o in zip(names, val, on)}
    for i, x in zip(ids_opt, opt):
        ranges[i["p"]][i["k"]] = x
    return menu, ranges


def test_scan_of_the_region_contains_the_champion(no_banco):
    bid, e = no_banco
    cfg = banco.ler_busca(bid)["config"]
    esp = Espaco.de_json(cfg["espaco"])
    camp = Combinacao.de_chave(e["combo"])
    menu, ranges = _scan_inputs(detalhe.regiao_para_varredura(bid, e["casa"]), cfg)
    base = perfil_do_menu({p: f["valor"] for p, f in ranges.items()}, menu).to_config()
    schema = registry.carregar(cfg["estrategia"]).params_schema
    assert esp.params(camp) in optimizer.combinacoes(optimizer.montar_espaco(schema, ranges))
    execution = optimizer.combinacoes_uteis(optimizer.espaco_util(
        optimizer.montar_espaco(SCHEMA_EXECUCAO, ranges), base))
    want = esp.perfil(camp, cfg["perfil_base"]).to_config()
    assert any(ExecutionProfile(**{**base, **x}).to_config() == want for x in execution)

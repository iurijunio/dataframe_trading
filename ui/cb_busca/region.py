"""Mine the region: writes a niche's region (`detalhe.regiao_para_varredura`) into the Scan menu."""
from __future__ import annotations

from dataclasses import dataclass

from dash import no_update

from ui.cb_pesquisa.combinacao import MENU_PERFIL, menu_do_perfil

# the Scan's walk-forward fields and their `wf_config` keys, in output order
WF_FIELDS = (("wf-treino", "treino_meses"), ("wf-teste", "teste_meses"),
             ("wf-passo", "passo_meses"), ("wf-holdout", "holdout_meses"))


@dataclass
class ScanFields:
    """The Scan's pattern-matching fields as the `ir` callback reads them."""
    ids_val: list
    vals: list
    ids_on: list
    ons: list
    ids_opt: list
    opts: list


def wf_of_region(region: dict) -> dict:
    """The search's walk-forward, as the Scan reads it from the wf-* fields."""
    wf = region.get("wf_config") or {}
    return {key: wf[key] for _cid, key in WF_FIELDS if key in wf}


def wf_outputs(region: dict | None) -> list:
    """The wf-* outputs: the search's values, or no_update when there is no region."""
    wf = wf_of_region(region) if region else {}
    return [wf.get(key, no_update) for _cid, key in WF_FIELDS]


def date_output(value):
    """A date for a DatePicker ("YYYY-MM-DD"), or no_update when empty."""
    return str(value)[:10] if value else no_update


def menu_outputs(menu: dict) -> list:
    """The `MENU_PERFIL` fields in output order (no_update where `menu` has nothing)."""
    return [menu.get(cid, no_update) for cid, _p in MENU_PERFIL]


def go_to_region(region: dict, cfg: dict, fields: ScanFields) -> tuple:
    """The region's ranges in the Scan fields, over the same period and fixed
    fields the search ran with. A field outside the region leaves "mine" (or an
    old mark would sweep what the search never varied). The combination open in
    the Backtest is forgotten: its holdout cut does not apply to the new mining.
    Returns (val, on, opt, *MENU_PERFIL, d-de, d-ate, holdout, btn-run, subtela,
    store); the wf-* fields come from `wf_outputs`."""
    ranges = region["campos"]
    menu, val_profile = menu_do_perfil({**cfg["perfil_base"], **(region.get("perfil_extras") or {})}) \
        if cfg.get("perfil_base") else ({}, {})
    menu.update({"e-timeframe": region["timeframe"], "e-ent-ini": region["entrada_inicio"],
                 "e-ent-fim": region["entrada_fim"], "e-dias": region["dias_semana"],
                 "e-direcao": region["direcao"], "e-stop-tipo": region["stop_tipo"],
                 "e-alvo-tipo": region["alvo_tipo"]})
    new = {**val_profile, **{k: r["valor"] for k, r in ranges.items()}}
    val = [new.get(i["p"], v) for i, v in zip(fields.ids_val, fields.vals)]
    on = [["on"] if ranges.get(i["p"], {}).get("on") else [] for i in fields.ids_on]
    opt = [ranges[i["p"]].get(i["k"], o) if i["p"] in ranges else o
           for i, o in zip(fields.ids_opt, fields.opts)]
    return (val, on, opt, *menu_outputs(menu), date_output(cfg.get("de")),
            date_output(cfg.get("ate")), no_update, no_update, "varredura", None)

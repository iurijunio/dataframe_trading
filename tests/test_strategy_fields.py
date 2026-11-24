"""Category parameters (schema `opcoes`) show as a dropdown that mines every option."""

from __future__ import annotations

from dash import dcc

from strategies import registry
from ui.components import controls
from ui.components.ficha import option_name


def _components(node, found=None):
    found = [] if found is None else found
    found.append(node)
    children = getattr(node, "children", None)
    for child in children if isinstance(children, (list, tuple)) else [children]:
        if child is not None and not isinstance(child, (str, int, float)):
            _components(child, found)
    return found


def _by_id(fields, wanted):
    return next(c for f in fields for c in _components(f) if getattr(c, "id", None) == wanted)


def test_exit_mode_is_a_dropdown_with_named_options():
    mod = registry.carregar("fechou_fora_dentro")
    value = _by_id(controls.campos_da_estrategia(mod), {"type": "val", "p": "saida"})
    assert isinstance(value, dcc.Dropdown)
    assert value.value == 3
    assert [o["label"] for o in value.options] == ["Sinal contrário", "Não sai", "Vira a mão", "Própria"]
    assert [o["value"] for o in value.options] == [0, 1, 2, 3]


def test_mining_a_category_sweeps_every_option():
    mod = registry.carregar("setup_cruzamento")
    fields = controls.campos_da_estrategia(mod)
    cells = {k: _by_id(fields, {"type": "opt", "p": "saida", "k": k}).value for k in ("de", "passo", "ate")}
    assert cells == {"de": 0, "passo": 1, "ate": 2}


def test_saved_mining_range_is_kept():
    mod = registry.carregar("fechou_fora_dentro")
    fields = controls.campos_da_estrategia(mod, {"saida": {"on": True, "valor": 1, "de": 1, "ate": 2}})
    assert _by_id(fields, {"type": "val", "p": "saida"}).value == 1
    assert _by_id(fields, {"type": "opt", "p": "saida", "k": "de"}).value == 1
    assert _by_id(fields, {"type": "opt", "p": "saida", "k": "ate"}).value == 2
    assert _by_id(fields, {"type": "opt-on", "p": "saida"}).value == ["on"]


def test_distance_unit_is_a_dropdown():
    mod = registry.carregar("tendencia_medias_abertura")
    value = _by_id(controls.campos_da_estrategia(mod), {"type": "val", "p": "unidade_distancia"})
    assert [o["label"] for o in value.options] == ["Pontos", "% da abertura"]


def test_numeric_parameters_stay_numeric():
    mod = registry.carregar("fechou_fora_dentro")
    value = _by_id(controls.campos_da_estrategia(mod), {"type": "val", "p": "periodo_bb"})
    assert isinstance(value, dcc.Input)


def test_sheet_shows_the_option_name():
    meta = registry.carregar("fechou_fora_dentro").params_schema
    assert option_name(meta["saida"], 2) == "Vira a mão"
    assert option_name(meta["saida"], 2.0) == "Vira a mão"
    assert option_name(meta["saida"], 9) == "9"
    assert option_name(meta["periodo_bb"], 20) == "20"

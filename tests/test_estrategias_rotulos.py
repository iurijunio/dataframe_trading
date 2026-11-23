"""New strategies must use short parameter labels (user rule of 2026-11-23):
long labels break the sidebar layout. `LEGACY` lists the strategies that
predate the rule; it never grows - a new strategy gets short labels instead."""
from strategies import registry

MAX_LABEL = 30
LEGACY = {
    "adx_direcao", "reversao_rsi", "rompimento_abertura", "rompimento_canal",
    "rompimento_ema_abertura", "setup_cruzamento", "tendencia_medias_abertura",
}


def test_new_strategy_labels_are_short():
    for info in registry.descobrir():
        if info["modulo"] in LEGACY:
            continue
        mod = registry.definir(info["modulo"])
        for key, spec in mod.params_schema.items():
            if key == "saida":
                continue
            label = spec["label"]
            assert len(label) <= MAX_LABEL, (
                f"{info['modulo']}: parameter '{key}' label '{label}' "
                f"has {len(label)} chars (max {MAX_LABEL})"
            )


def test_legacy_names_match_registered_modules():
    modules = {info["modulo"] for info in registry.descobrir()}
    assert LEGACY <= modules
    assert "fechou_fora_dentro" in modules - LEGACY

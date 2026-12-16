"""Evaluation tab: portfolio band, account curves scaled by contracts."""
import math

import pytest

from core.leitura.faixa import combine

EXP = {"3_meses": {"pregoes": 4, "p10": -30.0, "p50": 40.0, "p90": 110.0}}


def _track(values, exp=EXP, factor=1.0):
    days = list(range(1, len(values) + 1))
    return {"exp": exp, "dias": days, "regua": days, "valores": values,
            "fator": factor}


def test_portfolio_band_adds_half_widths_in_quadrature():
    c = combine([_track([0, 0, 0, 100]), _track([0, 0, 0, 20])])
    assert c["mediana"][-1] == pytest.approx(80)
    assert c["p10"][-1] == pytest.approx(80 - 70 * math.sqrt(2))
    assert c["p90"][-1] == pytest.approx(80 + 70 * math.sqrt(2))
    assert c["papel"][-1] == pytest.approx(120)
    assert c["diferenca_mediana"] == pytest.approx(40)


def test_expectation_follows_the_number_of_contracts():
    c = combine([_track([0, 0, 0, 0], factor=3.0)])
    assert c["mediana"][-1] == pytest.approx(120)
    assert c["p10"][-1] == pytest.approx(120 - 210)


def test_track_without_expectation_keeps_its_result_and_warns():
    c = combine([_track([5], exp={})])
    assert c["papel"] == [5] and c["mediana"] is None and c["p10"] is None
    assert "1 variante" in c["aviso"]


def test_no_tracks_gives_an_empty_curve():
    assert combine([])["dias"] == []


@pytest.mark.parametrize("by_variant,demo_on", [(False, False), (True, True)])
def test_variant_list_and_demo_chart_visibility(monkeypatch, by_variant, demo_on):
    from ui.cb_operacao import curvas
    empty = {origin: combine([]) for origin in ("papel", "real", "demo")}
    monkeypatch.setattr(curvas, "ler_curvas", lambda pid, lig: (empty, demo_on))
    out = curvas.desenhar(1, by_variant, 7 if by_variant else None)
    list_style, demo_style = out[-2:]
    assert (list_style == {"display": "none"}) is (not by_variant)
    assert (demo_style == {"display": "none"}) is (not demo_on)


def _paper(values):
    return {"exp": EXP, "dias": [1, 2, 3], "regua": [1.0, 2.0, 3.0],
            "valores": values, "fator": 1.0}


def test_account_ruler_starts_at_its_first_session():
    from core.leitura.conta import _desde
    track = _desde(_paper([9, 9, 9]), {2, 3}, {3: 50.0}, 2.0)
    assert track["dias"] == [2, 3] and track["regua"] == [1.0, 2.0]
    assert track["valores"] == [0.0, 50.0] and track["fator"] == 2.0


def test_ruler_stops_when_paper_traded_and_the_account_did_not_try():
    from core.leitura.conta import _desde
    assert _desde(_paper([9, 9, 0]), {1}, {}, 1.0)["regua"] == [1.0, 1.0, 2.0]


def test_account_day_unknown_to_paper_is_kept():
    from core.leitura.conta import _desde
    track = _desde(_paper([9, 9, 9]), {3, 4}, {4: 7.0}, 1.0)
    assert track["dias"] == [3, 4] and track["valores"] == [0.0, 7.0]
    assert track["regua"] == [1.0, 1.0]

from pathlib import Path

import pytest

from ui.portfolio.icons import OWN, icon

CSS = Path(__file__).resolve().parents[2] / "ui" / "assets" / "portfolio_v2.css"


def test_every_own_icon_has_its_css_rule():
    css = CSS.read_text(encoding="utf8")
    assert [name for name in OWN if f".pv2-ic-{name}{{" not in css] == []


def test_shared_icon_comes_from_the_app_set_and_unknown_fails():
    assert "ic-plus" in icon("plus").className
    assert icon("trash", 14).style == {"width": "14px", "height": "14px"}
    with pytest.raises(ValueError):
        icon("nope")

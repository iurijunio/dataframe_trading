"""The browser half of Portfolio v2 (`ui/assets/portfolio_v2.js`) agrees with the Python half.

The JS cannot import the Python names, so it repeats a few; this test is their single check.
"""

from __future__ import annotations

import re
from pathlib import Path

import dash

from ui.portfolio import ids
from ui.portfolio.callbacks import browser
from ui.portfolio.figures import COMBINED_KEY, CUT_PREFIX
from ui.portfolio.sections.cards import SLOT_CLASS
from ui.portfolio.sections.member_card import WHEN_EXCLUDED, WHEN_INCLUDED

SCRIPT = Path(__file__).resolve().parents[2] / "ui" / "assets" / "portfolio_v2.js"
CSS = SCRIPT.with_name("portfolio_v2.css")


def js_constant(name: str) -> str:
    found = re.search(rf'var {name} = "([^"]*)";', SCRIPT.read_text(encoding="utf-8"))
    assert found, name
    return found.group(1)


def test_names_repeated_in_the_script_match_python():
    assert js_constant("CUT_PREFIX") == CUT_PREFIX
    assert js_constant("COMBINED_KEY") == COMBINED_KEY
    assert js_constant("HIGHLIGHT_STORE") == ids.STORE_HIGHLIGHT
    assert js_constant("SLOT_CLASS") == SLOT_CLASS


def test_the_css_shows_one_look_per_card_state():
    css = CSS.read_text(encoding="utf-8")
    assert f".pv2-scard.pv2-excl .{WHEN_INCLUDED}" in css
    assert f".pv2-scard:not(.pv2-excl) .{WHEN_EXCLUDED}" in css
    assert ".pv2-left-h.pv2-hide{display:none;}" in css


def test_every_browser_function_is_defined_and_wired():
    app = dash.Dash(__name__)
    browser.register(app)
    script = SCRIPT.read_text(encoding="utf-8")
    wired = [cb for cb in app.callback_map.values() if "callback" not in cb]
    assert len(wired) == 4
    for name in ("figure", "legend", "highlight", "excluded"):
        assert re.search(rf"\b{name}: {name}\b", script), name
    outputs = " ".join(key for key in app.callback_map)
    for target in (f"{ids.CHART}.figure", f"{ids.COMBINED_SLOT}.className", ids.CARD_BOX_TYPE,
                   ids.LEGEND_CHIP_TYPE):
        assert target in outputs, target

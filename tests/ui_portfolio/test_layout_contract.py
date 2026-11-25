"""What the browser needs from the Portfolio v2 layout, checked without a browser.

Two errors found on screen: a callback listening to an id missing from the page (Dash
ReferenceError), and a component placed in a text prop such as an option label (React #31).
"""

from __future__ import annotations

import dash
from dash.development.base_component import Component

from core.portfolio.analysis.report import build_report
from tests.ui_portfolio.test_sections import five_states
from ui.portfolio import callbacks, ids, layout
from ui.portfolio.sections import cards, kpis, legend

APP_LEVEL = {"modo", ids.STORE_EXCLUDED, ids.STORE_OPEN}  # live in ui/app.py, outside the panel


def components(node):
    """Every component under `node`, through children and every other prop."""
    if isinstance(node, Component):
        yield node
        for prop in node._prop_names:
            yield from components(getattr(node, prop, None))
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from components(item)
    elif isinstance(node, dict):
        for item in node.values():
            yield from components(item)


def holds_component(value) -> bool:
    return any(True for _ in components(value))


def misplaced(node) -> list[str]:
    """`id.prop` of every prop other than children that holds a component (options labels included)."""
    found = []
    for comp in components(node):
        for prop in comp._prop_names:
            if prop != "children" and holds_component(getattr(comp, prop, None)):
                found.append(f"{type(comp).__name__}({getattr(comp, 'id', None)}).{prop}")
    return found


def test_every_string_id_a_callback_uses_is_on_the_page():
    app = dash.Dash(__name__)
    callbacks.register(app)
    page = {c.id for c in components(layout.panel()) if isinstance(getattr(c, "id", None), str)}
    used = set()
    for cb in app.callback_map.values():
        # pattern-matching ids come serialized ("{...}"): ALL accepts zero components on the page
        used |= {d["id"] for d in cb["inputs"] + cb["state"] if not d["id"].startswith("{")}
    assert sorted(used - page - APP_LEVEL) == []


def test_no_component_inside_a_text_prop():
    report = build_report(five_states())
    excluded = build_report(five_states(), frozenset({1}))
    nodes = [layout.panel(), cards.render(report), cards.render(excluded), kpis.render(excluded),
             legend.render(excluded, frozenset({"1"}))]
    assert [m for node in nodes for m in misplaced(node)] == []

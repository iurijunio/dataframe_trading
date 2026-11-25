"""The new Portfolio screen is a menu item beside the old one, shown and hidden by the menu."""

from __future__ import annotations

import pytest

from core import db_manager
from ui.app import build
from ui.portfolio import ids


@pytest.fixture
def app(_banco_isolado):
    with db_manager.connect_write() as con:
        db_manager.init_schema(con)
        con.execute("INSERT INTO instruments (symbol, description) VALUES ('WIN$N', 'test')")
        con.execute("INSERT INTO bars_m1 (symbol, ts, open, high, low, close, src_ingest_id) "
                    "VALUES ('WIN$N', TIMESTAMP '2026-01-05 09:00:00', 100, 101, 99, 100, 1)")
    return build()


def find(component, wanted):
    if getattr(component, "id", None) == wanted:
        return component
    children = getattr(component, "children", None)
    if children is None or isinstance(children, str):
        return None
    for child in children if isinstance(children, (list, tuple)) else [children]:
        hit = find(child, wanted)
        if hit is not None:
            return hit
    return None


def test_menu_has_the_new_screen_right_after_the_old_one(app):
    values = [o["value"] for o in find(app.layout, "modo").options]
    assert values[values.index("portfolio") + 1] == ids.MENU_VALUE
    for wanted in (ids.PANEL, ids.STORE_EXCLUDED, ids.STORE_OPEN):
        assert find(app.layout, wanted) is not None, wanted


def test_menu_shows_only_the_picked_portfolio_screen(app):
    callbacks = {cb["callback"].__name__: cb for cb in app.callback_map.values() if cb.get("callback")}
    menu = callbacks["modo"]["callback"].__wrapped__
    new = menu(ids.MENU_VALUE, "varredura")
    old = menu("portfolio", "varredura")
    assert new[-1] == {"display": "block"} and old[-1] == {"display": "none"}
    assert new[5] == {"display": "none"}  # the old Portfolio panel
    assert new[9] == {"display": "none"}  # the research sidebar


def every_id(component, found):
    if getattr(component, "id", None) is not None:
        found.append(str(component.id))
    children = getattr(component, "children", None)
    if children is not None and not isinstance(children, str):
        for child in children if isinstance(children, (list, tuple)) else [children]:
            every_id(child, found)
    return found


def test_layout_ids_are_unique(app):
    # Dash refuses a duplicated id only on the first page request (DuplicateIdError), not in build()
    found = every_id(app.layout, [])
    assert sorted({i for i in found if found.count(i) > 1}) == []

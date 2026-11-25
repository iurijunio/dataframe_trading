"""Component ids of the Portfolio v2 screen; every id carries the `pv2-` prefix."""

from __future__ import annotations

MENU_VALUE = "portfolio2"  # value of the screen in the app menu (`modo`)
PANEL = "pv2-panel"
MESSAGE = "pv2-message"  # notices (continuation failed, mixed currency)

# Top bar
TOPBAR = "pv2-topbar"
PORTFOLIO_SELECT = "pv2-portfolio"
NEW_TOGGLE = "pv2-new-toggle"
NEW_FORM = "pv2-new-form"
NEW_NAME = "pv2-new-name"
CREATE = "pv2-create"
CAPITAL_INPUT = "pv2-capital"
CAPITAL_LABEL = "pv2-capital-label"  # "Capital (R$)", follows the portfolio currency
CAPITAL_SAVE = "pv2-capital-save"
ADD_SELECT = "pv2-add-strategy"
ADD_BUTTON = "pv2-add"

# KPI strip and cards column
KPIS = "pv2-kpis"
CARDS = "pv2-cards"
RESTORE = "pv2-restore"
REMOVE_CONFIRM = "pv2-remove-confirm"

# Chart panel
CHART_TOOLS = "pv2-chart-tools"
CHART = "pv2-chart"
MODE = "pv2-mode"
RANGE = "pv2-range"
ZOOM_LABEL = "pv2-zoom-label"
ZOOM_RESET = "pv2-zoom-reset"
LEGEND = "pv2-legend"

# Stores
STORE_EXCLUDED = "pv2-excluded"  # variant ids switched off in this analysis only
STORE_OPEN = "pv2-open"  # portfolio id on screen; its change starts the live (second) load
STORE_HIDDEN = "pv2-hidden"  # chart line keys hidden by the legend eyes, per portfolio
STORE_HIGHLIGHT = "pv2-highlight"  # variant id of the card picked, or None
STORE_REMOVING = "pv2-removing"  # variant id waiting for the remove confirmation
STORE_CHANGED = "pv2-changed"  # members or capital changed: reload the portfolio
STORE_LIVE = "pv2-live"  # the live (second) load finished: render again with it
STORE_RANGE = "pv2-period"  # chart period picked by the pills: {"key", "rev"}

# Pattern-matching id types (one component per strategy)
INCLUDE_TYPE = "pv2-include"
REMOVE_TYPE = "pv2-remove"
CARD_TYPE = "pv2-card"
LEGEND_CHIP_TYPE = "pv2-legend-chip"


def include_switch(variant_id: int) -> dict:
    return {"type": INCLUDE_TYPE, "index": variant_id}


def remove_button(variant_id: int) -> dict:
    return {"type": REMOVE_TYPE, "index": variant_id}


def card(variant_id: int | str) -> dict:
    """Pick button of a card; the combined card uses the chart's combined line key."""
    return {"type": CARD_TYPE, "index": variant_id}


def legend_chip(line_key: str) -> dict:
    return {"type": LEGEND_CHIP_TYPE, "index": line_key}

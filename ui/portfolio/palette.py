"""One colour per strategy, shared by the cards and the chart so both always match."""

from __future__ import annotations

from ui import theme

# The mockup's order. Yellow stays out (it is the live colour), and green and pink
# too (money colours); with more strategies than colours the list repeats.
MEMBER_COLORS = (theme.ACCENT, theme.ACCENT_2, "#FF9F43", "#7C9CFF", "#FF7AE0", "#D4A373")
OFF_COLOR = theme.CINZA_FORA  # strategy without an active plan, or excluded from the analysis


def member_color(position: int) -> str:
    """Colour of the member at `position` in the report's member order."""
    return MEMBER_COLORS[position % len(MEMBER_COLORS)]

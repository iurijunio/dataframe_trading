"""Icons of the Portfolio v2 screen, drawn by a CSS mask like `ui/components/icones.py`.

The shapes are the approved mockup's own SVG paths (portfolio-v2-3c.html), kept as
data URIs in `ui/assets/portfolio_v2.css` (rule `.pv2-ic-<name>`), so the icon takes the
colour of the text around it. Plus and the warning triangle come from the app's set.
"""

from __future__ import annotations

from dash import html

from ui.components.icones import icone

# Each name needs its `.pv2-ic-<name>` rule in ui/assets/portfolio_v2.css
OWN = frozenset({"ban", "down", "eye", "eyeoff", "flask", "reset", "save", "trash", "up", "zoom"})
SHARED = {"plus": "plus", "alert": "triangle-alert"}


def icon(name: str, size: int = 15) -> html.Span:
    """An icon of `size` px; an unknown name fails at once instead of drawing nothing."""
    style = {"width": f"{size}px", "height": f"{size}px"}
    if name in SHARED:
        span = icone(SHARED[name])
        span.style = style
        return span
    if name not in OWN:
        raise ValueError(f"unknown icon: {name!r}")
    return html.Span(className=f"ic pv2-ic-{name}", style=style, **{"aria-hidden": "true"})

"""What fired a callback, read from Dash's context (passed in, so tests can hand a fake one)."""

from __future__ import annotations


def fired_value(context):
    return context.triggered[0]["value"] if context.triggered else None


def clicked(context) -> bool:
    """True only for a real click: a button that just appeared fires with n_clicks 0 or None."""
    return bool(fired_value(context))

"""Reads the capital typed in the top bar, pt-BR style ("10.000", "R$ 10.000,00", "200000.50").

A comma is the decimal mark and a dot the thousands mark. Without a comma, a dot is a thousands
mark only when it separates groups of three digits ("10.000"), so "0.5" stays a decimal. Same
reading as the old Portfolio screen, which the user already knows.
"""

from __future__ import annotations

import re

THOUSANDS = re.compile(r"[-+]?[1-9]\d{0,2}(\.\d{3})+")
CURRENCY_MARKS = ("US$", "R$")


def parse_capital(text: str | None) -> float | None:
    """The positive number typed, or None when it is empty, not a number or not positive."""
    if text is None:
        return None
    clean = str(text)
    for mark in CURRENCY_MARKS:
        clean = clean.replace(mark, "")
    clean = re.sub(r"\s", "", clean)
    if "," in clean or THOUSANDS.fullmatch(clean):
        clean = clean.replace(".", "").replace(",", ".")
    try:
        value = float(clean)
    except ValueError:  # swallow: not a number is an answer (None); the caller shows the invalid message
        return None
    return value if value > 0 else None

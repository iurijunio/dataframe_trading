"""The Scan range for one field of a niche region, on the grid that passes through the champion."""
from __future__ import annotations

import math


def scan_range(values, step, champion) -> dict:
    """From the members' smallest to largest value, narrowed onto the grid that
    passes through the champion's value. Narrowing (never widening) keeps the
    range inside the field's limits; without it the screen step could skip the
    champion (0.75, 1.25, 1.75 misses 1.5). Keys are the Scan menu's."""
    values = sorted(set(values) | {champion})
    if not step or step <= 0:
        return {"on": False, "de": champion, "ate": champion, "passo": step, "valor": champion}
    below = math.floor(round((champion - values[0]) / step, 9))
    above = math.floor(round((values[-1] - champion) / step, 9))
    low = _round_like(champion - below * step, step, champion)
    high = _round_like(champion + above * step, step, champion)
    return {"on": high > low, "de": low, "ate": high, "passo": step, "valor": champion}


def _decimals(x) -> int:
    return len(f"{float(x):.10f}".rstrip("0").split(".")[1])


def _round_like(x, step, champion):
    # 1.5 - 2 * 0.1 gives 1.2999999999999998: round to the step's (or the
    # champion's) decimals; integers stay integers for the int fields
    y = round(x, max(_decimals(step), _decimals(champion)))
    return int(y) if float(y).is_integer() and isinstance(champion, int) else y

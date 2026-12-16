"""Leitura: adds up the variants' results and expectations into one curve."""
from __future__ import annotations

import math

from .interpolacao import _faixa, _interp


def _walked(track: dict, day) -> float:
    """Sessions of expectation the track had covered up to `day`."""
    n = 0.0
    for d, r in zip(track["dias"], track["regua"]):
        if d > day:
            break
        n = r
    return n


def _point(tracks: list[dict], day) -> tuple[float, float | None, float | None]:
    """(median, p10, p90) of the sum on `day`. Half-widths add in quadrature,
    as for independent variants: adding the percentiles would be far too wide,
    and correlated variants make the true band wider than this one."""
    median, low, high, banded = 0.0, 0.0, 0.0, True
    for t in tracks:
        n = _walked(t, day)
        p10, p50, p90 = (_interp(t["exp"], k, n) for k in ("p10", "p50", "p90"))
        median += t["fator"] * p50
        if p10 is None or p90 is None:
            banded = False
            continue
        low += (t["fator"] * (p50 - p10)) ** 2
        high += (t["fator"] * (p90 - p50)) ** 2
    if not banded:
        return median, None, None
    return median, median - math.sqrt(low), median + math.sqrt(high)


def _cumulative(tracks: list[dict], days: list) -> list[float]:
    by_day = dict.fromkeys(days, 0.0)
    for t in tracks:
        for d, v in zip(t["dias"], t["valores"]):
            by_day[d] += v
    out, total = [], 0.0
    for d in days:
        total += by_day[d]
        out.append(total)
    return out


def _warning(missing: int) -> str | None:
    if not missing:
        return None
    return (f"{missing} variante{'s' if missing > 1 else ''} sem expectativa")


def combine(tracks: list[dict]) -> dict:
    """`tracks`: {exp, dias, regua, valores, fator} per variant."""
    days = sorted({d for t in tracks for d in t["dias"]})
    result = _cumulative(tracks, days)
    with_exp = [t for t in tracks if _interp(t["exp"], "p50", 0) is not None]
    missing = len(tracks) - len(with_exp)
    points = [_point(with_exp, d) for d in days] if with_exp else []
    median = [p[0] for p in points] or None
    p10 = [p[1] for p in points] if points and points[0][1] is not None else None
    p90 = [p[2] for p in points] if p10 else None
    band = None
    if result and p10 and not missing:
        band = _faixa(result[-1], p10[-1], median[-1], p90[-1])
    return {"dias": days, "papel": result, "mediana": median, "p10": p10,
            "p90": p90, "faixa_atual": band,
            "diferenca_mediana": result[-1] - median[-1] if median else None,
            "aviso": _warning(missing)}

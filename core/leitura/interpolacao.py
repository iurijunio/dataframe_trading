"""Leitura: the plan's expectation interpolated at any number of sessions."""
from __future__ import annotations

import math


# ------------------------------------------------- papel × esperado
def _marcos(expectativa: dict | None) -> list[dict]:
    return sorted((m for m in (expectativa or {}).values()
                   if isinstance(m, dict) and m.get("pregoes")
                   and m.get("p50") is not None),
                  key=lambda m: int(m["pregoes"]))


def _mediana(marcos: list[dict], n: float) -> float:
    """Reta entre marcos, a partir de zero no dia em que o plano passou a
    valer; depois do último marco, segue a inclinação do último trecho."""
    pts = [(0, 0.0), *((int(m["pregoes"]), float(m["p50"])) for m in marcos)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if n <= x1:
            return y0 + (y1 - y0) * (n - x0) / (x1 - x0)
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    return y1 + (y1 - y0) * (n - x1) / (x1 - x0)


def _interp(expectativa: dict | None, chave: str, n: float) -> float | None:
    """O valor esperado depois de `n` pregões do plano (n pode ser
    fracionário: o pregão de hoje conta pela parte já andada).

    A expectativa só tem marcos (3, 6, 12 meses — às vezes só o primeiro).
    A mediana cresce em reta: é a soma de n dias de mesma média. A largura
    da faixa NÃO: a dispersão de uma soma de n dias independentes cresce
    com √n, então p10/p90 = mediana(n) + (p_k(N) − p50(N))·√(n/N), com N o
    marco mais próximo. Faixa em reta a partir de zero seria estreita
    demais no começo — a primeira semana ruim pareceria "abaixo do p10".
    Depois do último marco vale a mesma regra, com a mediana estendida pela
    inclinação do último trecho e N = o último marco.
    """
    marcos = _marcos(expectativa)
    if not marcos:
        return None
    med = _mediana(marcos, n)
    if chave == "p50":
        return med
    com = [m for m in marcos if m.get(chave) is not None]
    if not com:
        return None
    perto = min(com, key=lambda m: (abs(n - int(m["pregoes"])),
                                    int(m["pregoes"])))
    N = int(perto["pregoes"])
    return med + (float(perto[chave]) - float(perto["p50"])) \
        * math.sqrt(max(n, 0) / N)


def _faixa(v: float, p10: float, p50: float, p90: float) -> str:
    if v < p10:
        return "abaixo_p10"
    if v < p50:
        return "p10_p50"
    if v <= p90:
        return "p50_p90"
    return "acima_p90"

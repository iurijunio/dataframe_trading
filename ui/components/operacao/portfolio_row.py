"""Operação: the portfolio total row that opens each part of the variants panel."""
from __future__ import annotations

from dash import html

from .base import _rotulo, _rs, _sinal


def total_stats(stats: list[dict]) -> dict:
    """Sums the variants of one part; accuracy is all wins over all closed."""
    pairs = [str(s["acerto"]).split("/") for s in stats if s.get("acerto")]
    wins = sum(int(g) for g, _ in pairs)
    closed = sum(int(f) for _, f in pairs)
    totals = [s["total"] for s in stats if s.get("total") is not None]
    return {"hoje": sum(float(s.get("hoje") or 0) for s in stats),
            "n": sum(int(s.get("n") or 0) for s in stats),
            "acerto": f"{wins}/{closed}" if closed else None,
            "total": sum(totals) if totals else None}


def _money(value) -> html.Span:
    return html.Span("—" if value is None else _rs(value),
                     className="op-var-v " + (_sinal(value) or ""))


def portfolio_row(part: str, st: dict, accuracy: tuple[str, str]) -> html.Div:
    text, title = accuracy
    label = _rotulo("Portfólio", "Soma das variantes listadas nesta parte. "
                    "Bom: Hoje e Total positivos. Ruim: Total negativo ou "
                    "perda de hoje perto do limite do dia.")
    return html.Div([
        html.Div(label, className="op-var-c-nome"),
        _money(st["hoje"]),
        html.Span(str(st["n"]), className="op-var-v"),
        html.Span(text, className="op-var-v", title=title),
        _money(st["total"]),
        html.Div(className="op-var-c-acao"),
    ], className=f"op-var-linha op-var-pf op-var-pf-{part}")

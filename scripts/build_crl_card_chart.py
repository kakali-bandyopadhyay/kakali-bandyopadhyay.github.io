#!/usr/bin/env python3
"""Draw the Credit Risk Lab card chart from the committed dashboard data (no typed-in figures)."""

from __future__ import annotations

import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
DATA = SITE / "credit-risk-lab" / "dashboard" / "data.json"
OUT = SITE / "assets" / "img" / "credit-risk-lab-card.svg"
INK, MUTE, BLUE, RED, OFFSET, GRID = "#1b1f4b", "#4f5b73", "#1f4e8c", "#b42318", "#7c8aa3", "#8a94a6"
W, H, X0 = 400, 312, 112
NAMES = {"VAR_99": "99% VaR", "ES_975": "97.5% ES", "IG_CS01": "IG CS01", "HY_CS01": "HY CS01"}


def render(data: dict) -> str:
    out = []

    def text(x, y, value, size=12.5, fill=INK, weight=400, anchor="start"):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    def bar(x, y, width, fill):
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(width, 1.5):.1f}" height="12" rx="2" fill="{fill}"/>')

    text(10, 20, "Which limits break? (% of limit used)", 13.5, weight=700)
    rows = [(NAMES[r["name"]], abs(r["measured"]) / r["limit"] * 100) for r in data["limits"] if r["measured"] is not None]
    unit = 176 / max(v for _, v in rows)
    y = 46
    for name, used in rows:
        breach = used > 100
        text(10, y + 10, name)
        bar(X0, y, used * unit, RED if breach else BLUE)
        label = f"{used:.0f}%" + (" ✕ Breach" if breach else "")
        text(X0 + max(used, 100) * unit + 7, y + 10, label, weight=700 if breach else 400)
        y += 21
    limit_x = X0 + 100 * unit
    out.append(f'<line x1="{limit_x:.1f}" y1="40" x2="{limit_x:.1f}" y2="{y - 4}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="3 2"/>')
    text(limit_x, 36, "limit", 11, MUTE, anchor="middle")
    jtd = next(r for r in data["limits"] if r["name"] == "JTD_SINGLE_NAME")
    text(10, y + 10, "Single names")
    text(X0, y + 10, f'{jtd["breach_count"]} over the {jtd["limit"] / 1e6:.0f}m limit ✕ Breach', weight=700)

    y += 28
    out.append(f'<line x1="10" y1="{y}" x2="{W - 10}" y2="{y}" stroke="#d9dee8"/>')
    text(10, y + 21, "What drives the 99% VaR? (USD k, by rating)", 13.5, weight=700)
    parts = [(r, data["contributions"][r] / 1000) for r in ("AA", "A", "BBB", "BB", "B", "CCC")]
    low, high = min(v for _, v in parts), max(v for _, v in parts)
    scale = 190 / (high - low)
    zero = X0 + 30 - low * scale
    y += 33
    top = y
    for rating, value in parts:
        text(10, y + 10, rating)
        width = abs(value) * scale
        if round(value):
            bar(zero - width if value < 0 else zero, y, width, OFFSET if value < 0 else BLUE)
        shown = f"{value:,.0f}".replace("-", "−")
        text(zero - width - 6 if value < 0 else zero + width + 6, y + 10, shown, anchor="end" if value < 0 else "start")
        y += 19
    out.append(f'<line x1="{zero:.1f}" y1="{top - 3}" x2="{zero:.1f}" y2="{y - 3}" stroke="{GRID}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Arial,Helvetica,sans-serif">'
            f'<rect width="{W}" height="{H}" fill="#ffffff"/>' + "".join(out) + "</svg>\n")


if __name__ == "__main__":
    OUT.write_text(render(json.loads(DATA.read_text(encoding="utf-8"))), encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(SITE)}")

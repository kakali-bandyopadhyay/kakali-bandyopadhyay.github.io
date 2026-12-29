#!/usr/bin/env python3
"""Draw the investment-operations case-study charts from that repository's committed inputs and workbook outputs (no typed-in results)."""

from __future__ import annotations

import csv
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
CASE = SITE.parent / "invops-recon-transformation"
IMG = SITE / "assets" / "img"
RECONS = (("R1", "Positions"), ("R2", "Cash"), ("R3", "Trades"), ("R4", "Book positions"), ("R5", "Tax lots"))
INK, MUTE, TEAL, GREY, RED, GREEN, LINE = "#1d2f36", "#4f5b73", "#145a6e", "#8c99ad", "#a12a2a", "#1e7a46", "#d9dee8"
W = 400


def read(path: str, key: str) -> dict[str, dict]:
    with (CASE / path).open(encoding="utf-8-sig", newline="") as handle:
        return {row[key]: row for row in csv.DictReader(handle)}


def load() -> dict:
    """Manual items a day per reconciliation (volume x unmatched share), checked against the workbook totals, and two points of the NPV line."""
    volume, rate, cells = read("inputs/assumptions_v1.csv", "id"), read("inputs/metrics_v2.csv", "id"), read("out/cell_map.csv", "name")
    items = []
    for code, name in RECONS:
        records = Decimal(volume[f"VOL_{code}"]["value"])
        items.append((name, *(records * (1 - Decimal(rate[f"AM_{state}_{code}"]["value"])) for state in ("ASIS", "TOBE"))))
    for column, output in ((1, "OUT_MANUAL_ASIS"), (2, "OUT_MANUAL_TOBE")):
        if abs(sum(row[column] for row in items) - Decimal(cells[output]["value"])) > Decimal("0.001"):
            raise ValueError(f"manual items do not add up to {output}")
    return {"items": items, "volume": sum(Decimal(volume[f"VOL_{code}"]["value"]) for code, _ in RECONS),
            "npv": Decimal(cells["OUT_NPV"]["value"]), "break_even": Decimal(cells["OUT_BE_VOL_DAY"]["value"])}


def whole(value: Decimal) -> str:
    return f"{int(value.quantize(Decimal(1), ROUND_HALF_UP)):,}".replace("-", "−")


def label(out: list, x, y, value, size=12.5, fill=INK, weight=400, anchor="start"):
    out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')


def svg(out: list, height: int) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" font-family="Arial,Helvetica,sans-serif">'
            f'<rect width="{W}" height="{height}" fill="#ffffff"/>' + "".join(out) + "</svg>\n")


def work_chart(data: dict) -> str:
    out: list[str] = []
    label(out, 10, 20, "Manual items a day, by reconciliation", 13.5, weight=700)
    for x, fill, name in ((10, GREY, "Today (exact match only)"), (190, TEAL, "Proposed")):
        out.append(f'<rect x="{x}" y="31" width="11" height="11" rx="2" fill="{fill}"/>')
        label(out, x + 16, 41, name, 12, MUTE)
    x0, scale, top, pitch = 108, Decimal(240) / max(row[1] for row in data["items"]), 54, 38
    for index, (name, today, proposed) in enumerate(data["items"]):
        y = top + index * pitch
        label(out, 10, y + 18, name)
        for offset, value, fill in ((0, today, GREY), (14, proposed, TEAL)):
            width = float(value * scale)
            out.append(f'<rect x="{x0}" y="{y + offset}" width="{width:.1f}" height="12" rx="2" fill="{fill}"/>')
            label(out, x0 + width + 6, y + offset + 10.5, whole(value), 12, INK, 700)
    bottom = top + pitch * len(data["items"])
    out.append(f'<line x1="{x0}" y1="{top - 4}" x2="{x0}" y2="{bottom - 8}" stroke="{LINE}"/>')
    label(out, 10, bottom + 10, "Book positions: today's rate is an assumption, not a run result.", 11.5, MUTE)
    return svg(out, bottom + 22)


def npv_chart(data: dict) -> str:
    """NPV is linear in volume when the mix is fixed, so two workbook results fix the line."""
    out: list[str] = []
    label(out, 10, 20, "Three-year value by daily volume (USD, NPV)", 13.5, weight=700)
    v0, v1, npv = float(data["volume"]), float(data["break_even"]), float(data["npv"])
    slope = -npv / (v1 - v0)
    low, high, left, right, zero = 5000, 9500, 30, 380, 92

    def at(volume: float) -> tuple[float, float]:
        return left + (volume - low) / (high - low) * (right - left), zero - slope * (volume - v1) * 0.00052

    (xa, ya), (xb, yb), (x0, y0), (x1, y1) = at(low), at(high), at(v0), at(v1)
    out.append(f'<line x1="{left}" y1="{zero}" x2="{right}" y2="{zero}" stroke="{MUTE}"/>')
    label(out, left, zero - 7, "0: value covers the cost", 11.5, MUTE)
    out.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="{TEAL}" stroke-width="2.5"/>')
    for x, y, fill in ((x0, y0, RED), (x1, y1, GREEN)):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{fill}" stroke="#ffffff" stroke-width="2"/>')
    label(out, x0 + 13, y0 + 11, f"Assumed volume: {whole(data['npv'])}", weight=700)
    label(out, x1 + 6, zero + 20, "Break-even", weight=700)
    axis = 206
    out.append(f'<line x1="{left}" y1="{axis}" x2="{right}" y2="{axis}" stroke="{LINE}"/>')
    for x, y, value in ((x0, y0, data["volume"]), (x1, y1, data["break_even"])):
        out.append(f'<line x1="{x:.1f}" y1="{y + 7:.1f}" x2="{x:.1f}" y2="{axis}" stroke="{MUTE}" stroke-dasharray="3 3"/>')
        label(out, x, axis + 16, whole(value), 12.5, INK, 700, "middle")
    label(out, right, axis + 32, "records a day, same mix", 11.5, MUTE, anchor="end")
    return svg(out, axis + 42)


CHARTS = {"manual-work": work_chart, "break-even": npv_chart}

if __name__ == "__main__":
    loaded = load()
    for name, draw in CHARTS.items():
        path = IMG / f"invops-recon-transformation-{name}.svg"
        path.write_text(draw(loaded), encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(SITE)}")

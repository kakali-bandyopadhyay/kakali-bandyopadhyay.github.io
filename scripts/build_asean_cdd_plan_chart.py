"""Draw the plan-uplift chart for the packaged-food due diligence case study from the workbook.

Run from the site folder: python scripts/build_asean_cdd_plan_chart.py
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT.parent / "asean-packaged-food-cdd" / "model" / "cdd_model.xlsx"
OUT = ROOT / "assets" / "img" / "asean-packaged-food-cdd-bridge.svg"
INK, MUTE, LINE, GREY, BLUE, RED = "#1b1f4b", "#4f5b73", "#d9dee8", "#8794a3", "#17395a", "#b42318"
W, H, LEFT, UNIT = 440, 222, 128, 9.2


def load() -> list[tuple[str, float]]:
    book = load_workbook(BOOK, data_only=True, read_only=True)
    entry = next(r[7] for r in book["Target"].iter_rows(values_only=True) if r[0] == "USD total" and r[1] == "Both" and r[2] == 2025)
    net = next(r for r in book["Value_Bridge"].iter_rows(values_only=True) if r[0] == "Net uplift")
    book.close()
    return [("EBITDA today", entry), ("Plan, low case", net[1]), ("Plan, base case", net[2]), ("Plan, high case", net[3])]


def render(rows: list[tuple[str, float]]) -> str:
    def text(x, y, body, size=13, fill=INK, weight=400, anchor="start"):
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
                f'text-anchor="{anchor}">{body}</text>')

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
             f'font-family="Arial,Helvetica,sans-serif"><rect width="{W}" height="{H}" fill="#ffffff"/>',
             text(10, 21, "The plan is small next to today’s EBITDA", 14, INK, 700),
             text(10, 40, "USD m a year, all bars on the same scale from zero", 12, MUTE)]
    for tick in (0, 10, 20):
        x = LEFT + tick * UNIT
        parts.append(f'<line x1="{x:.1f}" y1="52" x2="{x:.1f}" y2="194" stroke="{MUTE if tick == 0 else LINE}"/>')
        parts.append(text(x, 211, tick, 12, MUTE, anchor="middle"))
    for i, (label, value) in enumerate(rows):
        y = 60 + 34 * i
        width = max(abs(value) * UNIT, 1.5)
        x = LEFT if value >= 0 else LEFT - width
        colour = GREY if i == 0 else BLUE if value >= 0 else RED
        parts.append(text(10, y + 14, label))
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="20" fill="{colour}"/>')
        shown = f"{value:.1f}" if i == 0 else f"{value:+.2f}".replace("-", "−")
        parts.append(text(LEFT + max(value, 0) * UNIT + 7, y + 14, shown, 13, RED if value < 0 else INK, 700))
    return "".join(parts) + "</svg>\n"


if __name__ == "__main__":
    OUT.write_text(render(load()), encoding="utf-8", newline="\n")
    print(OUT)

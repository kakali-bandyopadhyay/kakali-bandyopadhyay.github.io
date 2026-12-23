"""Draw the brand-growth-diagnostic featured-card image from the published tables and FINDINGS.md.

Run from the site folder: python scripts/build_bgd_card_chart.py
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINDINGS = ROOT.parent / "brand-growth-diagnostic" / "FINDINGS.md"
OUT = ROOT / "assets" / "img" / "brand-growth-diagnostic-card.svg"
_spec = importlib.util.spec_from_file_location("build_bgd_chart", ROOT / "scripts" / "build_bgd_chart.py")
chart = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chart)
INK, MUTE, LINE, BLUE, GREY = chart.INK, chart.MUTE, chart.LINE, chart.BLUE, chart.GREY
W, H, LEFT, RIGHT = 400, 316, 160, 330


def results() -> list[tuple[str, int, int, int]]:
    found = FINDINGS.read_text(encoding="utf-8")
    rows = []
    for label, name in (("Right driver", "Right driver named (made-up tables)"), ("Guardrails kept", "Guardrails, tested on the model")):
        m = re.search(re.escape(f"| {name} |") + r" (\d+) of (\d+) \| (\d+) of (\d+) \|", found)
        rows.append((label, int(m[1]), int(m[3]), int(m[2])))
    return rows


def render(shares: list[dict], tests: list[tuple[str, int, int, int]]) -> str:
    text = chart.text

    def x(value):
        return LEFT + (value + 9) / 15.5 * (RIGHT - LEFT)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
             f'font-family="Arial,Helvetica,sans-serif"><rect width="{W}" height="{H}" fill="#ffffff"/>',
             text(10, 20, "Whose share really changed? (share points)", 13.5, INK, 700),
             f'<line x1="{x(0):.1f}" y1="32" x2="{x(0):.1f}" y2="164" stroke="{MUTE}"/>']
    for i, row in enumerate(shares):
        y = 43 + 22 * i
        clear = row["low"] > 0 or row["high"] < 0
        colour = BLUE if clear else GREY
        parts.append(text(10, y + 4, row["label"].replace("private label", "own label"), 12.5))
        parts.append(f'<line x1="{x(row["low"]):.1f}" y1="{y}" x2="{x(row["high"]):.1f}" y2="{y}" stroke="{colour}" stroke-width="2"/>')
        parts.append(f'<circle cx="{x(row["share_change"]):.1f}" cy="{y}" r="5" fill="{colour if clear else "#ffffff"}" stroke="{colour}" stroke-width="2"/>')
        parts.append(text(340, y + 4, chart.signed(row["share_change"]) if clear else "unclear", 12.5, INK if clear else MUTE, 700 if clear else 400))
    parts.append(text(10, 182, "Lines: 95% range. Hollow: could be noise, no driver named.", 11.5, MUTE))
    parts.append(f'<line x1="10" y1="195" x2="390" y2="195" stroke="{LINE}"/>')
    parts.append(text(10, 216, "Can the answer be trusted? (test runs passed)", 13.5, INK, 700))
    y = 230
    for label, with_skill, without, total in tests:
        parts.append(text(10, y + 11, label, 12.5))
        for name, value, colour, weight in (("diagnostic", with_skill, BLUE, 700), ("AI alone", without, GREY, 400)):
            parts.append(f'<rect x="122" y="{y}" width="{140 * value / total:.1f}" height="14" rx="3" fill="{colour}"/>')
            parts.append(text(270, y + 11, f"{value} of {total} {name}", 12, INK, weight))
            y += 18
        y += 6
    return "".join(parts) + "</svg>\n"


if __name__ == "__main__":
    OUT.write_text(render(chart.load(), results()), encoding="utf-8", newline="\n")
    print(OUT)

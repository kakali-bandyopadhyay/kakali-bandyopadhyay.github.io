"""Draw the share-change chart for the brand-growth-diagnostic case study.

Reads the published share_range.csv tables in the sibling repository.
Run from the site folder: python scripts/build_bgd_chart.py
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "brand-growth-diagnostic" / "data" / "derived"
OUT = ROOT / "assets" / "img" / "brand-growth-diagnostic-share-change.svg"
BRANDS = (
    ("cold_cereal", "584", "Cold cereal, 584"),
    ("cold_cereal", "194", "Cold cereal, 194"),
    ("cold_cereal", "794", "Cold cereal, 794"),
    ("bath_tissues", "595", "Bath tissue, 595"),
    ("bath_tissues", "PL", "Bath tissue, private label"),
    ("crackers_misc_bkd_fd", "1075", "Crackers, 1075"),
)
INK, MUTE, LINE, BLUE, GREY = "#1b1f4b", "#4f5b73", "#d9dee8", "#1f4e8c", "#7d889b"
W, LEFT, RIGHT, TOP, STEP = 640, 190, 500, 62, 32


def load() -> list[dict]:
    rows = []
    for folder, owner, label in BRANDS:
        with (DATA / folder / "share_range.csv").open(encoding="utf-8-sig", newline="") as handle:
            row = next(r for r in csv.DictReader(handle) if r["brand_owner"] == owner)
        rows.append({"label": label, **{k: float(row[k]) for k in ("share_change", "low", "high")}})
    return rows


def signed(value: float) -> str:
    return f"{value:+.1f}".replace("-", "\u2212")


def x(value: float) -> float:
    return LEFT + (value + 10) / 18 * (RIGHT - LEFT)


def text(px, py, body, size=13, fill=INK, weight=400, anchor="start") -> str:
    return (f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{body}</text>')


def render(rows: list[dict]) -> str:
    bottom = TOP + STEP * len(rows)
    height = bottom + 52
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" '
             f'font-family="Arial,Helvetica,sans-serif"><rect width="{W}" height="{height}" fill="#ffffff"/>',
             text(10, 20, "Change in share of panel spend, in share points", 14, INK, 700),
             text(10, 39, "Weeks 2-26 against weeks 28-52. Lines show the 95% range.", 12, MUTE)]
    for tick in (-8, -4, 0, 4, 8):
        colour = MUTE if tick == 0 else LINE
        parts.append(f'<line x1="{x(tick):.1f}" y1="{TOP - 8}" x2="{x(tick):.1f}" y2="{bottom}" stroke="{colour}"/>')
        parts.append(text(x(tick), bottom + 17, signed(tick)[:-2] if tick else "0", 12, MUTE, anchor="middle"))
    for i, row in enumerate(rows):
        y = TOP + STEP * i + 8
        clear = row["low"] > 0 or row["high"] < 0
        colour = BLUE if clear else GREY
        parts.append(text(10, y + 4.5, row["label"]))
        parts.append(f'<line x1="{x(row["low"]):.1f}" y1="{y}" x2="{x(row["high"]):.1f}" y2="{y}" stroke="{colour}" stroke-width="2"/>')
        parts.append(f'<circle cx="{x(row["share_change"]):.1f}" cy="{y}" r="5.5" fill="{colour if clear else "#ffffff"}" stroke="{colour}" stroke-width="2"/>')
        note = "" if clear else ", not clear"
        parts.append(text(RIGHT + 12, y + 4.5, signed(row["share_change"]) + note, 13, INK if clear else MUTE, 700 if clear else 400))
    parts.append(text(10, bottom + 41, "Filled: clear change. Hollow: the range includes zero, so no driver is named.", 12, MUTE))
    return "".join(parts) + "</svg>\n"


if __name__ == "__main__":
    OUT.write_text(render(load()), encoding="utf-8", newline="\n")
    print(OUT)

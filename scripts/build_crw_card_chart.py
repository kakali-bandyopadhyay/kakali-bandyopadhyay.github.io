#!/usr/bin/env python3
"""Draw the Close Recon Workbench charts from that repository's committed fixtures and owner list (no typed-in results)."""

from __future__ import annotations

import csv
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
LAB = SITE.parent / "close-recon-workbench"
FIXTURES = LAB / "fixtures"
IMG = SITE / "assets" / "img"
PANELS = {"card": ("ageing", "split"), "ageing": ("ageing",), "split": ("split",)}
SPLIT_CASE = "V01"
INK, MUTE, BLUE, GREY, AMBER, AMBER_BG, LINE = "#1b1f4b", "#4f5b73", "#1f4e8c", "#a9b4c6", "#8a5300", "#fff1d6", "#d9dee8"
W, X0, COL = 400, 62, 56


def read(name: str) -> list[dict]:
    with (FIXTURES / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load() -> dict:
    """The last snapshot of the episode oracle with its business dates, and one market-value split with the owner of each cause."""
    runs, episodes = read("k1_episode_runs.csv"), read("k1_episode_expected.csv")
    last = max(int(row["after_run_seq"]) for row in episodes)
    complete: dict[str, bool] = {}
    for row in runs:
        complete[row["as_of_date"]] = complete.get(row["as_of_date"], False) or row["status"] == "COMPLETE"
    bridge = next(row for row in read("k3_r4_bridge.csv") if row["case_id"] == SPLIT_CASE)
    owners = dict(re.findall(r"^  (\w+): (.+)$", (LAB / "config" / "ownership.yml").read_text(encoding="utf-8"), re.M))
    return {"complete": complete, "episodes": [row for row in episodes if int(row["after_run_seq"]) == last],
            "bridge": bridge, "owners": owners}


def label(out: list, x, y, value, size=12.5, fill=INK, weight=400, anchor="start"):
    out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')


def ageing_panel(out: list, data: dict) -> int:
    """Break timeline; returns the height used."""
    days = sorted(data["complete"])
    left = {day: X0 + index * COL for index, day in enumerate(days)}
    breaks = sorted({row["break_label"] for row in data["episodes"]})
    label(out, 10, 20, "Which breaks are still open, and for how long?", 13.5, weight=700)
    top, pitch = 50, 24
    bottom = top + pitch * len(breaks)
    for day in days:
        if not data["complete"][day]:
            out.append(f'<rect x="{left[day]}" y="28" width="{COL}" height="{bottom - 28}" fill="{AMBER_BG}"/>')
            label(out, left[day] + COL / 2, bottom + 14, "feed incomplete: no break is resolved", 11.5, AMBER, 700, "middle")
        label(out, left[day] + COL / 2, 42, f"{date.fromisoformat(day).day} Dec", 11.5, MUTE, anchor="middle")
    for index, name in enumerate(breaks):
        y = top + index * pitch
        label(out, 10, y + 15, "Break " + name.removeprefix("K"))
        rows = sorted((r for r in data["episodes"] if r["break_label"] == name), key=lambda r: int(r["episode_no"]))
        for row in rows:
            is_open = row["status"] == "OPEN"
            end = left[days[-1]] + COL if is_open else left[row["resolved_on"]]
            start = left[row["first_seen"]]
            out.append(f'<rect x="{start + 2}" y="{y + 4}" width="{end - start - 4}" height="14" rx="3" fill="{BLUE if is_open else GREY}"/>')
        final = rows[-1]
        if final["status"] == "OPEN":
            age = int(final["age"])
            state = "back" if int(final["episode_no"]) > 1 else ("new" if final["first_seen"] == days[-1] else "open")
            note = f"{state}, {age} day{'' if age == 1 else 's'}"
        else:
            note = "resolved"
        label(out, left[days[-1]] + COL + 7, y + 15, note, 12.5, INK if final["status"] == "OPEN" else MUTE, 700 if final["status"] == "OPEN" else 400)

    return bottom + 26


def split_panel(out: list, data: dict, y: int) -> int:
    """Market-value difference between the two books by cause; returns the bottom edge."""
    row = data["bridge"]
    causes = [("Quantity", "qty_effect", "QTY_DIFF"), ("Price", "price_effect", "PRICE_DIFF"), ("FX rate", "fx_effect", "FX_RATE_DIFF")]
    total = Decimal(row["mv_ibor_usd"]) - Decimal(row["mv_abor_usd"])
    if sum(Decimal(row[column]) for _, column, _ in causes) != total:
        raise ValueError("the effects do not add up to the market-value difference")
    label(out, 10, y + 21, f"Why do the two books differ by USD {total:,.2f}?", 13.5, weight=700)
    y += 32
    for index, (cause, column, reason) in enumerate(causes):
        amount, line = Decimal(row[column]), y + index * 24
        width = max(2, round(float(amount / total) * 150))
        label(out, 10, line + 14, cause)
        out.append(f'<rect x="64" y="{line + 3}" width="{width}" height="14" rx="{min(3, width // 2)}" fill="{BLUE}"/>')
        label(out, 286, line + 14, f"{amount:,.2f}", weight=700, anchor="end")
        label(out, 296, line + 14, data["owners"][reason], 11.5, MUTE)
    label(out, 10, y + 88, "One break per cause, with an owner. Worked example, synthetic data.", 11.5, MUTE)
    return y + 100


def render(data: dict, panels: tuple = PANELS["card"]) -> str:
    out: list[str] = []
    y = ageing_panel(out, data) if "ageing" in panels else 0
    if "split" in panels:
        if y:
            out.append(f'<line x1="10" y1="{y}" x2="{W - 10}" y2="{y}" stroke="{LINE}"/>')
        y = split_panel(out, data, y)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {y}" width="{W}" height="{y}" font-family="Arial,Helvetica,sans-serif">'
            f'<rect width="{W}" height="{y}" fill="#ffffff"/>' + "".join(out) + "</svg>\n")


if __name__ == "__main__":
    loaded = load()
    for name, panels in PANELS.items():
        path = IMG / f"close-recon-workbench-{name}.svg"
        path.write_text(render(loaded, panels), encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(SITE)}")

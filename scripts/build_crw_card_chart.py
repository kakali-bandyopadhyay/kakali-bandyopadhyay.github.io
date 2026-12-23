#!/usr/bin/env python3
"""Draw the Close Recon Workbench card chart from that repository's committed episode fixtures (no typed-in results)."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
FIXTURES = SITE.parent / "close-recon-workbench" / "fixtures"
OUT = SITE / "assets" / "img" / "close-recon-workbench-card.svg"
INK, MUTE, BLUE, GREY, AMBER, AMBER_BG, LINE = "#1b1f4b", "#4f5b73", "#1f4e8c", "#a9b4c6", "#8a5300", "#fff1d6", "#d9dee8"
W, H, X0, COL = 400, 298, 62, 56


def read(name: str) -> list[dict]:
    with (FIXTURES / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load() -> dict:
    """The last snapshot of the episode oracle, plus the business dates and whether each had a complete run."""
    runs, episodes = read("k1_episode_runs.csv"), read("k1_episode_expected.csv")
    last = max(int(row["after_run_seq"]) for row in episodes)
    complete: dict[str, bool] = {}
    for row in runs:
        complete[row["as_of_date"]] = complete.get(row["as_of_date"], False) or row["status"] == "COMPLETE"
    return {"complete": complete, "episodes": [row for row in episodes if int(row["after_run_seq"]) == last]}


def render(data: dict) -> str:
    out = []

    def text(x, y, value, size=12.5, fill=INK, weight=400, anchor="start"):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    days = sorted(data["complete"])
    left = {day: X0 + index * COL for index, day in enumerate(days)}
    breaks = sorted({row["break_label"] for row in data["episodes"]})
    text(10, 20, "Which breaks are still open, and for how long?", 13.5, weight=700)
    top, pitch = 50, 24
    bottom = top + pitch * len(breaks)
    for day in days:
        if not data["complete"][day]:
            out.append(f'<rect x="{left[day]}" y="28" width="{COL}" height="{bottom - 28}" fill="{AMBER_BG}"/>')
            text(left[day] + COL / 2, bottom + 14, "feed incomplete: no break is resolved", 11.5, AMBER, 700, "middle")
        text(left[day] + COL / 2, 42, f"{date.fromisoformat(day).day} Dec", 11.5, MUTE, anchor="middle")
    for index, label in enumerate(breaks):
        y = top + index * pitch
        text(10, y + 15, "Break " + label.removeprefix("K"))
        rows = sorted((r for r in data["episodes"] if r["break_label"] == label), key=lambda r: int(r["episode_no"]))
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
        text(left[days[-1]] + COL + 7, y + 15, note, 12.5, INK if final["status"] == "OPEN" else MUTE, 700 if final["status"] == "OPEN" else 400)

    y = bottom + 26
    out.append(f'<line x1="10" y1="{y}" x2="{W - 10}" y2="{y}" stroke="{LINE}"/>')
    text(10, y + 21, "Who signs the close? Three different people", 13.5, weight=700)
    y += 32
    steps, width, gap = [("Prepare", "preparer"), ("Review", "reviewer"), ("Approve", "approver, locks")], 112, 22
    for index, (step, who) in enumerate(steps):
        x = 10 + index * (width + gap)
        out.append(f'<rect x="{x}" y="{y}" width="{width}" height="40" rx="6" fill="#e8eef8" stroke="{BLUE}"/>')
        text(x + width / 2, y + 17, step, 12.5, weight=700, anchor="middle")
        text(x + width / 2, y + 32, who, 11.5, MUTE, anchor="middle")
        if index < len(steps) - 1:
            ax = x + width + 4
            out.append(f'<path d="M{ax} {y + 20}h9m-4 -4l5 4l-5 4" fill="none" stroke="{BLUE}" stroke-width="1.6"/>')
    text(10, y + 58, "Complete new data before the lock: sign-off starts again.", 11.5, MUTE)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Arial,Helvetica,sans-serif">'
            f'<rect width="{W}" height="{H}" fill="#ffffff"/>' + "".join(out) + "</svg>\n")


if __name__ == "__main__":
    OUT.write_text(render(load()), encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(SITE)}")

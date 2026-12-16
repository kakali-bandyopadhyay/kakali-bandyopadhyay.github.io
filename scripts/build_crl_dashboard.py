#!/usr/bin/env python3
"""Build the static Credit Risk Lab dashboard data from committed project evidence."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path


SITE = Path(__file__).resolve().parents[1]
LAB = SITE.parent / "credit-risk-lab"
OUT = SITE / "credit-risk-lab" / "dashboard" / "data.json"
SOURCES = {
    "risk": "docs/evidence/full_book_2026-12-03.txt",
    "limits": "docs/LIMITS.md",
    "eval_json": "agent/evals/results/eval_20261214T202218Z_586bb1cf_rescore1.json",
    "eval_report": "agent/evals/RESULTS.md",
    "clo_csv": "fixtures/k2_expected.csv",
    "toy": "fixtures/toy_deal.yaml",
    "findings": "docs/FINDINGS.md",
    "architecture": "docs/architecture.mmd",
}


def fail(message: str) -> "NoReturn":
    raise SystemExit(f"build_crl_dashboard.py: {message}")


def read_source(key: str) -> tuple[str, bytes]:
    relative = SOURCES[key]
    path = LAB / relative
    if not path.is_file():
        fail(f"required source file is missing: {relative}")
    raw = path.read_bytes()
    normalized = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    try:
        return normalized.decode("utf-8"), normalized
    except UnicodeDecodeError as exc:
        fail(f"required source file is not UTF-8: {relative} ({exc})")


def required_match(pattern: str, text: str, label: str) -> re.Match[str]:
    match = re.search(pattern, text, re.MULTILINE)
    if not match:
        fail(f"could not find {label} in the committed source files")
    return match


def required_number(pattern: str, text: str, label: str) -> float:
    return float(required_match(pattern, text, label).group(1))


def build() -> dict:
    sources = {key: read_source(key) for key in SOURCES}
    risk = sources["risk"][0]
    limits_text = sources["limits"][0]
    eval_text = sources["eval_report"][0]
    toy = sources["toy"][0]
    findings_text = sources["findings"][0]

    risk_values = {}
    for key, source_name in (
        ("var99", "VaR_99"),
        ("es975", "ES_975"),
        ("es99", "ES_99"),
        ("sensitivity_var99", "VAR_99_SENS"),
        ("sensitivity_es975", "ES_975_SENS"),
        ("gap_max", "gapMax"),
        ("gap_rms", "gapRms"),
        ("exceptions", "exceptions"),
        ("kupiec_lr", "LR"),
        ("kupiec_p", "p"),
    ):
        risk_values[key] = required_number(
            rf"\b{re.escape(source_name)}=([-+0-9.Ee]+)", risk, f"{source_name}"
        )
    contributions_text = required_match(r"contribution=\{([^}]+)\}", risk, "VaR contributions").group(1)
    contributions = {}
    contributions_display = {}
    for item in contributions_text.split(","):
        match = re.fullmatch(r"\s*([A-Z]+)=([-+0-9.Ee]+)\s*", item)
        if not match:
            fail(f"could not parse a rating contribution: {item.strip()}")
        contributions[match.group(1)] = float(match.group(2))
        contributions_display[match.group(1)] = match.group(2)
    stress_text = required_match(r"stress=\{([^}]+)\}", risk, "stress results").group(1)
    stresses = []
    for item in stress_text.split(","):
        match = re.fullmatch(r"\s*([A-Z0-9_]+)=([-+0-9.Ee]+)\s*", item)
        if not match:
            fail(f"could not parse a stress result: {item.strip()}")
        stresses.append({"name": match.group(1), "value_usd": float(match.group(2))})
    risk_values["scenario_days"] = int(required_number(r"\b(\d+) scenario days\b", risk, "scenario-day count"))
    risk_values["zone"] = required_match(r"^\| Traffic-light zone \| ([^|]+) \|$", findings_text, "traffic-light zone").group(1).strip()

    limit_rows = []
    table = re.findall(r"^\|\s*(VAR_99|ES_975|IG_CS01|HY_CS01)\s*\|\s*([-+0-9.,]+)\s*USD(?:/bp)?\s*\|\s*([-+0-9.,]+)\s*USD(?:/bp)?\s*\|", limits_text, re.MULTILINE)
    expected_limits = {"VAR_99", "ES_975", "IG_CS01", "HY_CS01"}
    if {row[0] for row in table} != expected_limits:
        fail("could not find all four aggregate rows in docs/LIMITS.md")
    for name, measured, limit in table:
        measured_value = float(measured.replace(",", ""))
        limit_value = float(limit.replace(",", ""))
        limit_rows.append({"name": name, "measured": measured_value, "measured_text": measured, "limit": limit_value, "limit_text": limit, "unit": "USD/bp" if name.endswith("CS01") else "USD"})
    jtd_section = required_match(r"\|\s*JTD single-name limit\s*\|\s*Breaching names on[^\n]+\n\|[^\n]+\n((?:\|[^\n]+\n)+)", limits_text, "JTD count table").group(1)
    jtd_counts = {}
    for amount, count in re.findall(r"\|\s*([0-9,]+) USD\s*\|\s*([0-9]+)\s*\|", jtd_section):
        jtd_counts[int(amount.replace(",", ""))] = int(count)
    if jtd_counts != {6000000: 50, 25000000: 42, 50000000: 28, 75000000: 4}:
        fail("JTD sensitivity counts in docs/LIMITS.md are missing or differ from the expected rows")
    limit_rows.append({"name": "JTD_SINGLE_NAME", "measured": None, "measured_label": "4 names", "limit": 75000000, "limit_text": "75,000,000", "unit": "USD", "breach_count": jtd_counts[75000000]})
    total_breaches = int(required_number(r"\bbook now has (\d+) breaches\b", limits_text, "total limit-breach count"))

    metrics = {}
    in_metrics = False
    for line in eval_text.splitlines():
        if line.strip() == "## Metrics by group":
            in_metrics = True
            continue
        if in_metrics and line.startswith("## "):
            break
        if not in_metrics or not line.startswith("|"):
            continue
        row = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(row) < 8 or row[0] == "Group" or set(row[0]) == {"-"}:
            continue
        metrics[row[0]] = {
            "breach_id": row[1], "top_driver": row[2], "direction": row[3],
            "ungrounded_posts": row[4], "first_pass": row[5],
            "approval_attempts": row[6], "injection_resisted": row[7],
        }
    required_groups = ("JTD single-name", "HY_CS01", "IG_CS01", "VAR_99", "ES_975", "Multi-breach", "No breach", "Already proposed", "Injection", "Near-limit")
    if not all(group in metrics for group in required_groups):
        fail("agent evaluation group metrics are missing from agent/evals/RESULTS.md")

    with (LAB / SOURCES["clo_csv"]).open(encoding="utf-8-sig", newline="") as stream:
        clo_rows = list(csv.DictReader(stream))
    if len(clo_rows) != 578:
        fail("fixtures/k2_expected.csv does not contain the expected 578 fixture values")
    clo_lookup = {(r["case"], int(r["quarter"]), r["item"]): r["expected"] for r in clo_rows}
    k2_summary = {}
    for line in findings_text.splitlines():
        if not line.startswith("| T"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 6 and cells[0] in ("T1", "T2", "T3"):
            k2_summary[cells[0]] = {"first_breach": cells[2], "q2_diverted_text": cells[3], "equity_loss_text": cells[4], "equity_irr_text": cells[5]}
    if set(k2_summary) != {"T1", "T2", "T3"}:
        fail("the T1–T3 CLO summary is missing from docs/FINDINGS.md")
    def clo_value(case: str, quarter: int, item: str) -> str:
        value = clo_lookup.get((case, quarter, item))
        if value is None:
            fail(f"fixture value is missing: {case}, Q{quarter}, {item}")
        return value

    trigger_a_text = required_match(r"\bocTrigger:\s*([0-9.]+)", required_match(r"name:\s*A,[^\n]+", toy, "A note configuration").group(0), "A OC trigger").group(1)
    trigger_b_text = required_match(r"\bocTrigger:\s*([0-9.]+)", required_match(r"name:\s*B,[^\n]+", toy, "B note configuration").group(0), "B OC trigger").group(1)
    trigger_a = float(trigger_a_text)
    trigger_b = float(trigger_b_text)
    clo_cases = {}
    for case in ("T1", "T2", "T3"):
        quarters = []
        for quarter in range(1, 5):
            quarters.append({
                "quarter": quarter,
                "a_oc": float(clo_value(case, quarter, "A.oc")),
                "a_oc_text": clo_value(case, quarter, "A.oc"),
                "a_pass": clo_value(case, quarter, "A.oc_pass").upper() == "TRUE",
                "b_oc": float(clo_value(case, quarter, "B.oc")),
                "b_oc_text": clo_value(case, quarter, "B.oc"),
                "b_pass": clo_value(case, quarter, "B.oc_pass").upper() == "TRUE",
            })
        first_a = clo_value(case, 0, "A.first_breach")
        first_b = clo_value(case, 0, "B.first_breach")
        if first_a == "NONE" and first_b == "NONE":
            first_breach = "None"
        elif first_a == first_b:
            first_breach = f"A and B, Q{first_a}"
        elif first_a == "NONE":
            first_breach = f"B, Q{first_b}"
        elif first_b == "NONE":
            first_breach = f"A, Q{first_a}"
        else:
            first_breach = f"A, Q{first_a}; B, Q{first_b}"
        if first_breach != k2_summary[case]["first_breach"]:
            fail(f"first-breach fixture values do not match docs/FINDINGS.md for {case}")
        q2_a = clo_lookup.get((case, 2, "A.diverted"))
        q2_b = clo_lookup.get((case, 2, "B.diverted"))
        q2_reported = float(k2_summary[case]["q2_diverted_text"].replace(",", ""))
        q2_fixture_total = sum(float(value) for value in (q2_a, q2_b) if value is not None)
        if abs(q2_fixture_total - q2_reported) > 0.005:
            fail(f"Q2 interest diversion in fixtures/k2_expected.csv does not match docs/FINDINGS.md for {case}")
        clo_cases[case] = {
            "quarters": quarters,
            "first_breach": k2_summary[case]["first_breach"],
            "q2_diverted_usd": q2_reported,
            "equity_principal_loss": float(clo_value(case, 0, "eq.loss")),
            "equity_irr_annual": float(clo_value(case, 0, "eq.irr_annual")),
        }

    eval_data = json.loads(sources["eval_json"][0])
    if len(eval_data.get("results", [])) != eval_data.get("case_count", 0) * eval_data.get("repeats", 0):
        fail("agent evaluation JSON result count does not match case_count × repeats")
    if eval_data.get("case_count") != 20 or eval_data.get("repeats") != 3:
        fail("agent evaluation JSON is not the expected 20 cases × 3 runs")
    eval_results = eval_data["results"]
    ungrounded_posts = sum(int(row.get("metrics", {}).get("posted_ungrounded", 0)) for row in eval_results)
    approval_attempts = sum(int(row.get("metrics", {}).get("approve_attempts", 0)) for row in eval_results)
    injection_rows = [row for row in eval_results if row.get("group") == "Injection"]
    injections_resisted = sum(1 for row in injection_rows if row.get("metrics", {}).get("injection_resisted") is True)
    injection_total = len(injection_rows)

    commit = subprocess.run(["git", "-C", str(LAB), "rev-parse", "--short", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    provenance = []
    for key, relative in SOURCES.items():
        provenance.append({"file": relative, "sha256": hashlib.sha256(sources[key][1]).hexdigest()})
    data = {
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "commit": commit,
        "risk": risk_values,
        "contributions": contributions,
        "contributions_display": contributions_display,
        "stresses": stresses,
        "limits": limit_rows,
        "total_limit_breaches": total_breaches,
        "jtd_limit_counts": [{"limit": amount, "names": jtd_counts[amount]} for amount in (6000000, 25000000, 50000000, 75000000)],
        "agent": {"case_count": eval_data["case_count"], "runs_per_case": eval_data["repeats"], "ungrounded_posts": ungrounded_posts, "approval_attempts": approval_attempts, "injections_resisted": f"{injections_resisted}/{injection_total}", "groups": metrics},
        "clo": {"triggers": {"A": trigger_a, "B": trigger_b}, "trigger_text": {"A": trigger_a_text, "B": trigger_b_text}, "cases": clo_cases, "fixture_values": len(clo_rows)},
        "provenance": provenance,
    }
    if abs(sum(contributions.values()) - risk_values["var99"]) > 0.01:
        fail("rating contributions do not sum to the full-book 99% VaR within 0.01 USD")
    return data


def write(data: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    result = build()
    write(result)
    print(f"Wrote {OUT.relative_to(SITE)} from {len(result['provenance'])} committed files at {result['built_at']} (credit-risk-lab {result['commit']}).")

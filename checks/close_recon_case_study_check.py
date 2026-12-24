from __future__ import annotations

import csv
import re
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parent / "close-recon-workbench"
PAGE_PATH = ROOT / "case-studies" / "close-recon-workbench.html"
PAGE = PAGE_PATH.read_text(encoding="utf-8")
FINDINGS = (LAB / "FINDINGS.md").read_text(encoding="utf-8")
DESIGN = (LAB / "DESIGN.md").read_text(encoding="utf-8")
README = (LAB / "README.md").read_text(encoding="utf-8")
BLOB = "https://github.com/kakali-bandyopadhyay/close-recon-workbench/blob/main/"


def plain(fragment: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def fixture(name: str) -> list[dict]:
    with (LAB / "fixtures" / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


class CloseReconCaseStudyCheck(unittest.TestCase):
    def test_head_hero_and_back_link(self):
        self.assertEqual(PAGE.count('<link rel="icon" href="/assets/favicon-32x32.png" sizes="32x32">'), 1)
        self.assertEqual(PAGE.count('<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">'), 1)
        self.assertEqual(PAGE.count('<link rel="stylesheet" href="../assets/style.css?v=20261119p1">'), 1)
        self.assertIn(".cs-hero{background:linear-gradient(135deg,#06334f 0%,#0b5785 55%,#137bb8 100%)}", PAGE)
        self.assertIn("Case study · simulated scenario · synthetic data · worked example", PAGE)
        self.assertEqual(PAGE.count('href="/?track=operations"'), 2)

    def test_section_order(self):
        self.assertEqual(re.findall(r'<h2 id="([^"]+)">', PAGE),
                         ["problem", "approach", "matching", "books", "ageing", "signoff", "testing", "platform", "checks", "claims"])

    def test_links_and_images_resolve(self):
        ids = set(re.findall(r'\bid="([^"]+)"', PAGE))
        for target in re.findall(r'(?:href|src)="([^"]+)"', PAGE):
            if target.startswith("#"):
                self.assertIn(target[1:], ids)
            elif target.startswith(BLOB):
                self.assertTrue((LAB / target.removeprefix(BLOB)).is_file(), target)
            elif not urlsplit(target).scheme:
                path = urlsplit(target).path
                base = ROOT / path.lstrip("/") if path.startswith("/") else PAGE_PATH.parent / path
                self.assertTrue((base / "index.html" if base.is_dir() else base).is_file(), target)
        for name in ("versions", "architecture"):
            self.assertTrue((ROOT / f"assets/img/src/close-recon-workbench-{name}.mmd").is_file())

    def test_results_are_in_the_source_files(self):
        text = plain(PAGE)
        for shown, source, where in (
            ("29 of 29", "29/29 rows", FINDINGS), ("18 of 18", "18/18 rows across four snapshots", FINDINGS),
            ("104 of 104", "104/104 rows", FINDINGS), ("361 tests, 0 skipped", "361 total, 0 failed, 0 errors, 0 skipped", FINDINGS),
            ("12,921 labelled rows", "12,921 labelled rows per seed", FINDINGS),
            ("2,422, 2,562 and 2,511 labelled rows", "2,422 / 2,562 / 2,511 labelled rows, 0 differences", FINDINGS),
            ("17 relief cases", "| 17 cases |", FINDINGS), ("20 tax-lot case-dates", "| 20 case-dates |", FINDINGS), ("21 valuation cases", "| 21 cases |", FINDINGS),
            ("about 200 positions, with 39 planted cases", "about 200 positions, 39 labelled cases", FINDINGS), ("1.000000", "accuracy 1.000000", FINDINGS),
            ("20,000 records: from 29–47 s to under 1 s", "from 29–47 s to under 1 s", FINDINGS),
            ("about fourfold", "about fourfold", FINDINGS), ("USD 10,000", "USD 10,000", DESIGN),
            ("0–1, 2–5, 6–10, 11–30", "`0–1`, `2–5`, `6–10`, `11–30`", DESIGN), ("Spring Boot 4.1.2", "| Spring Boot | 4.1.2 |", DESIGN),
        ):
            self.assertIn(shown, text)
            self.assertIn(source, where)

    def test_worked_matching_cases_match_the_fixture(self):
        inputs, expected = fixture("k1_day1_input.csv"), fixture("k1_day1_expected.csv")

        def values(case, side, column):
            return [float(row[column]) for row in inputs if row["case_id"] == case and row["side"] == side]

        def outcomes(case):
            return [(row["outcome"], row["reason_code"], row["signed_diff"]) for row in expected if row["case_id"] == case]

        self.assertEqual((values("C14", "INT", "quantity"), values("C14", "EXT", "quantity")), ([300, 300, 400], [1000]))
        self.assertEqual(outcomes("C14"), [("MATCH", "", "")])
        self.assertEqual((values("C19", "INT", "amount"), values("C19", "EXT", "amount")), ([100, 200, 100, 200], [300]))
        self.assertEqual(outcomes("C19"), [("BREAK", "MANY_TO_ONE_AMBIGUOUS", "")])
        self.assertEqual((values("C20", "INT", "amount"), values("C20", "EXT", "amount")), ([1000, 1000.03], [1000.01, 999.98]))
        self.assertEqual(outcomes("C20"), [("MATCH", "", ""), ("BREAK", "AMOUNT_DIFF", "0.05")])
        self.assertEqual((values("C24", "INT", "closing_balance"), values("C24", "EXT", "closing_balance")), ([105000], [104975]))
        self.assertEqual(outcomes("C24"), [("BREAK", "BALANCE_DIFF", "25.00")])
        self.assertEqual(outcomes("C18"), [("BREAK", "AMOUNT_DIFF", "25.00")])

    def test_two_book_results_match_the_findings_tables(self):
        def cells(source, label, occurrence=0):
            return [line for line in source.splitlines() if label in line][occurrence]

        for label, occurrence, shown in (("| Matched automatically |", 0, "Positions matched automatically"), ("| Breaks |", 0, "Position and valuation breaks"),
                                         ("| Matched automatically |", 1, "Tax lots matched automatically"), ("| Breaks |", 1, "Tax-lot breaks")):
            expected = [value.strip() for value in cells(FINDINGS, label, occurrence).strip("|").split("|")][-4:]
            self.assertEqual(re.findall(r"<td>(.*?)</td>", cells(PAGE, f"<td>{shown}</td>"))[1:], expected, shown)

    def test_worked_two_book_cases_match_the_fixtures(self):
        bridge = next(row for row in fixture("k3_r4_bridge.csv") if row["case_id"] == "V01")
        for column in ("qty_effect", "price_effect", "fx_effect"):
            self.assertIn(f"{float(bridge[column]):,.2f}", PAGE)
        self.assertIn(f"{float(bridge['mv_ibor_usd']) - float(bridge['mv_abor_usd']):,.2f}", PAGE)
        with (LAB / "crw-simulator/src/main/resources/catalogue/book_expected.csv").open(encoding="utf-8", newline="") as handle:
            rows = [row for row in csv.DictReader(handle) if row["case_id"] == "E07" and row["recon_type"] == "R5" and row["outcome"] == "BREAK" and row["stage"] == "BASE"]
        first = [(row["reason_code"], row["usd_effect"]) for row in rows if row["as_of_date"] == "2026-12-24"]
        later = sorted(row["reason_code"] for row in rows if row["as_of_date"] == "2026-12-28")
        self.assertEqual(first, [("LOT_RELIEF_METHOD_MISMATCH", "800.00")])
        self.assertEqual(later, ["BOOK_COST_DIFF", "MISSING_EXTERNAL", "MISSING_INTERNAL"])

    def test_authorship_is_verbatim_from_the_readme(self):
        section = README.split("## Authorship", 1)[1].split("\n## ", 1)[0].replace("`", "")
        self.assertIn(" ".join(section.split()), plain(PAGE))

    def test_banned_and_firm_terms_absent(self):
        text = plain(PAGE).lower()
        terms = ["production", "enterprise", "validated", "hand-coded", "personal prototype", "laptop", "self-directed", "exactly-once"]
        local = ROOT / "checks" / "scan-terms.local.txt"
        terms += [line.strip().lower() for line in local.read_text(encoding="utf-8").splitlines() if line.strip()]
        for term in terms:
            self.assertNotIn(term, text)


if __name__ == "__main__":
    unittest.main()

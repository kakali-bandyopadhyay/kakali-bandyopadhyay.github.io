from __future__ import annotations

import csv
import importlib.util
import re
import unittest
from decimal import ROUND_HALF_UP, Decimal
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT.parent / "invops-recon-transformation"
PAGE_PATH = ROOT / "case-studies" / "invops-recon-transformation.html"
PAGE = PAGE_PATH.read_text(encoding="utf-8")
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
STUDY = (CASE / "docs" / "CASE_STUDY.md").read_text(encoding="utf-8")
FINDINGS = (CASE / "FINDINGS.md").read_text(encoding="utf-8")
README = (CASE / "README.md").read_text(encoding="utf-8")
REPO = "https://github.com/kakali-bandyopadhyay/invops-recon-transformation"
WORKBOOK = REPO + "/raw/main/out/invops_business_case.xlsx"


def plain(fragment: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def table(path: str, key: str, value: str) -> dict[str, str]:
    with (CASE / path).open(encoding="utf-8-sig", newline="") as handle:
        return {row[key]: row[value] for row in csv.DictReader(handle)}


def rows(section: str) -> list[list[str]]:
    part = PAGE.split(f'<h2 id="{section}">', 1)[1].split("<h2 ", 1)[0]
    return [[plain(cell) for cell in re.findall(r"<td>(.*?)</td>", row)] for row in re.findall(r"<tr>(<td>.*?)</tr>", part)]


OUT = {name: text.replace("-", "−") for name, text in table("out/cell_map.csv", "name", "display").items()}
ASSUMED = table("inputs/assumptions_v1.csv", "id", "value")
RATES = table("inputs/metrics_v2.csv", "id", "value")
TARGETS = table("inputs/targets_v1.csv", "id", "value")
CARD = next(body for body in re.findall(r'<div class="card" data-tracks="operations transformation strategy">(.*?)\n  </div>', INDEX, re.S)
            if "Reconciliation transformation case" in body)


class InvopsCaseStudyCheck(unittest.TestCase):
    def test_head_hero_and_buttons(self):
        for tag in ('<link rel="icon" href="/assets/favicon-32x32.png" sizes="32x32">', '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">',
                    '<link rel="stylesheet" href="../assets/style.css?v=20261119p1">'):
            self.assertEqual(PAGE.count(tag), 1)
        self.assertIn(".cs-hero{background:linear-gradient(135deg,#0c3340 0%,#145a6e 55%,#22809a 100%)}", PAGE)
        self.assertIn('<span class="cs-pill">Case study · simulated scenario · synthetic data · worked example</span>', PAGE)
        self.assertEqual(re.findall(r"<h1>(.*?)</h1>", PAGE), ["When does a reconciliation transformation pay for itself?"])
        self.assertEqual(PAGE.count('href="/?track=operations"'), 2)
        self.assertEqual(re.findall(r'class="cs-btn[^"]*" href="([^"]+)">([^<]+)', PAGE),
                         [(WORKBOOK, "Open the business case (Excel)"), (REPO + "/blob/main/docs/CASE_STUDY.md", "Full write-up"),
                          (REPO + "/blob/main/FINDINGS.md", "Findings"), (REPO, "Code")])

    def test_section_order(self):
        self.assertEqual(re.findall(r'<h2 id="([^"]+)">', PAGE),
                         ["problem", "approach", "work", "flow", "owners", "case", "roadmap", "adoption", "numbers", "claims"])

    def test_links_and_images_resolve(self):
        ids = set(re.findall(r'\bid="([^"]+)"', PAGE))
        for target in re.findall(r'(?:href|src)="([^"]+)"', PAGE + CARD.replace('href="case-studies/', 'href="/case-studies/')):
            if target.startswith("#"):
                self.assertIn(target[1:], ids)
            elif target.startswith("https:"):
                self.assertTrue(target.startswith(REPO), target)
                self.assertTrue((CASE / re.sub(r"^/(blob|raw)/main/", "", target.removeprefix(REPO))).exists() if target != REPO else True, target)
            else:
                path = urlsplit(target).path
                base = ROOT / path.lstrip("/") if path.startswith("/") else PAGE_PATH.parent / path
                self.assertTrue((base / "index.html" if base.is_dir() else base).is_file(), target)
        self.assertTrue((ROOT / "assets/img/src/invops-recon-transformation-flow.mmd").is_file())

    def test_headline_results_match_the_workbook_outputs(self):
        text, card = plain(PAGE), plain(CARD)
        for shown in (f"from {OUT['OUT_MANUAL_ASIS']} to {OUT['OUT_MANUAL_TOBE']} a day", f"{OUT['OUT_MANUAL_ASIS']} → {OUT['OUT_MANUAL_TOBE']}",
                      f"{OUT['OUT_FTE_RELEASED']} FTE", f"{OUT['OUT_BE_VOL_DAY']} records a day", f"{OUT['OUT_BE_VOL_MULT']} times the volume",
                      OUT["OUT_NPV"], f"({OUT['OUT_ASIS_R4_SHARE']})", f"USD {OUT['OUT_CAPVALUE_ANNUAL']} a year",
                      f"USD {int(ASSUMED['IMPL']):,} to implement", f"USD {int(ASSUMED['RUN']):,} a year to run"):
            self.assertIn(shown, text)
        self.assertIn(f"{OUT['OUT_MANUAL_ASIS']} manual items a day would fall to {OUT['OUT_MANUAL_TOBE']}, with break-even at {OUT['OUT_BE_VOL_DAY']} records a day", card)
        self.assertEqual(OUT["OUT_PAYBACK_MONTH"], "none within 36 months")

    def test_sensitivity_table(self):
        self.assertEqual([row[1] for row in rows("case")],
                         [OUT[name] for name in ("OUT_NPV", "OUT_SENS_AD_LO_NPV", "OUT_SENS_AD_MID_NPV", "OUT_SENS_AD_HI_NPV", "OUT_SENS_AM_DN_NPV", "OUT_SENS_AM_UP_NPV")])
        labels = " ".join(row[0] for row in rows("case"))
        for value in (ASSUMED["ADOPT_Y1"], ASSUMED["ADOPT_Y2"], ASSUMED["ADOPT_Y3"], TARGETS["SENS_AD_LO"], TARGETS["SENS_AD_MID"], TARGETS["SENS_AD_HI"]):
            self.assertIn(f"{Decimal(value):.0%}", labels)
        self.assertEqual(TARGETS["SENS_AM_SHIFT"], "0.05")

    def test_match_rate_table_matches_the_inputs(self):
        for code, row in zip(("R1", "R2", "R3", "R4", "R5"), rows("numbers"), strict=True):
            today = "70% (assumption)" if code == "R4" else f"{Decimal(RATES[f'AM_ASIS_{code}']):.2%}"
            self.assertEqual(row[1:], [f"{int(ASSUMED[f'VOL_{code}']):,}", today, f"{Decimal(RATES[f'AM_TOBE_{code}']):.2%}"])
        self.assertEqual(Decimal(RATES["AM_ASIS_R4"]), Decimal("0.7"))
        self.assertEqual(sum(int(ASSUMED[f"VOL_R{n}"]) for n in range(1, 6)), 5500)

    def test_owners_follow_the_write_up(self):
        for team, _, codes in rows("owners"):
            for code in re.split(r"\s*,\s*", codes):
                self.assertTrue([line for line in STUDY.splitlines() if line.startswith(f"| {code} ") and f"| {team} " in line], f"{code}: {team}")
        self.assertEqual(len(set(re.findall(r"^\| ([A-Z]+_[A-Z_]+)", STUDY.split("## 3.")[0], re.M))), 20)

    def test_other_counts_are_in_the_sources(self):
        text = plain(PAGE)
        for shown, source, where in (("four epics, twelve stories", "four epics and twelve user stories", STUDY), ("USD 295,045", "295,045", FINDINGS),
                                     ("20 consecutive business days", "twenty consecutive business days", STUDY)):
            self.assertIn(shown, text)
            self.assertIn(source, where)
        tests = sum(len(re.findall(r"^def test_", path.read_text(encoding="utf-8"), re.M)) for path in (CASE / "tests").glob("test_*.py"))
        self.assertIn(f"{tests} automated tests", text)
        self.assertIn(f"weekly active users at {Decimal(TARGETS['TGT_ACTIVE']):.0%}", text)
        self.assertIn(f"at least {Decimal(TARGETS['TGT_AI_ACCEPT']):.0%}", text)

    def test_charts_match_the_inputs(self):
        spec = importlib.util.spec_from_file_location("build_invops_charts", ROOT / "scripts/build_invops_charts.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = module.load()
        for name, draw in module.CHARTS.items():
            saved = (ROOT / f"assets/img/invops-recon-transformation-{name}.svg").read_text(encoding="utf-8")
            self.assertEqual(saved, draw(data), name)
        alt = re.search(r'manual-work\.svg"[^>]*alt="([^"]+)"', PAGE)[1]
        shown = [int(value.quantize(Decimal(1), ROUND_HALF_UP)) for row in data["items"] for value in row[1:]]
        self.assertEqual([int(value) for value in re.findall(r"\d+", alt)], shown)

    def test_card(self):
        self.assertEqual(INDEX.count("<h3>Reconciliation transformation case</h3>"), 1)
        self.assertEqual(re.findall(r'<a href="([^"]+)">(.*?)</a>', CARD),
                         [("case-studies/invops-recon-transformation.html", "Case study"), (REPO + "/blob/main/FINDINGS.md", "Findings"), (REPO, "Code")])
        self.assertLess(INDEX.rindex("<h3>Close recon workbench</h3>"), INDEX.index("<h3>Reconciliation transformation case</h3>"))

    def test_authorship_and_closing_note(self):
        line = "Designed by Kakali Bandyopadhyay; workbook and pack built with an AI coding agent from a written brief."
        self.assertIn(line, README)
        self.assertIn(line, plain(PAGE))
        self.assertLess(PAGE.index(line), PAGE.index('<p class="note">'))

    def test_banned_and_firm_terms_absent(self):
        text = plain(PAGE + CARD).lower()
        terms = ["production", "enterprise", "validated", "hand-coded", "personal prototype", "laptop", "self-directed"]
        local = ROOT / "checks" / "scan-terms.local.txt"
        if local.is_file():
            terms += [line.strip().lower() for line in local.read_text(encoding="utf-8").splitlines() if line.strip()]
        for term in terms:
            self.assertNotIn(term, text)


if __name__ == "__main__":
    unittest.main()

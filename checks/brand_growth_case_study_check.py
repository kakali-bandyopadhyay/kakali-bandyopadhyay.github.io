from __future__ import annotations

import importlib.util
import re
import unittest
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parent / "brand-growth-diagnostic"
PAGE_PATH = ROOT / "case-studies" / "brand-growth-diagnostic.html"
PAGE = PAGE_PATH.read_text(encoding="utf-8")
BLOB = "https://github.com/kakali-bandyopadhyay/brand-growth-diagnostic/blob/main/"


def plain(fragment: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def source(name: str) -> str:
    return " ".join((LAB / name).read_text(encoding="utf-8").replace("**", "").split())


TEXT, FINDINGS, GUIDE = plain(PAGE), source("FINDINGS.md"), source("BUILD_GUIDE.md")
README, MEMO, DATA = source("README.md"), source("sample/cold_cereal_584/memo.md"), source("DATA_AND_LICENCE.md")


class BrandGrowthCaseStudyCheck(unittest.TestCase):
    def test_head_hero_and_back_link(self):
        self.assertEqual(PAGE.count('<link rel="icon" href="/assets/favicon-32x32.png" sizes="32x32">'), 1)
        self.assertEqual(PAGE.count('<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">'), 1)
        self.assertEqual(PAGE.count('<link rel="stylesheet" href="../assets/style.css?v=20261119p1">'), 1)
        self.assertIn(".cs-hero{background:linear-gradient(135deg,#0b1f73 0%,#173fb8 55%,#2f62e0 100%)}", PAGE)
        self.assertIn("Case study · public household panel · worked example", PAGE)
        self.assertEqual(PAGE.count('href="/?track=strategy"'), 2)

    def test_section_order(self):
        ids = re.findall(r'<h2 id="([^"]+)">', PAGE)
        self.assertEqual(ids, ["problem", "approach", "answer", "found", "works", "helps", "changed", "research", "checks", "claims"])
        toc = PAGE.split('<nav class="toc"', 1)[1].split("</nav>", 1)[0]
        self.assertEqual(re.findall(r'href="#([^"]+)"', toc), ids[2:])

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

    def test_results_are_in_the_source_files(self):
        for shown, found, where in (
            ("18 of 18 10 of 18", "| 18 of 18 | 10 of 18 |", FINDINGS),
            ("33 of 33 13 of 33", "| 33 of 33 | 13 of 33 |", FINDINGS),
            ("25 of 33", "| 25 | 33 | 13 |", FINDINGS),
            ("one driver, when there was no clear change 0 of 3 3 of 3", "One driver when there is no clear change | 0 | 3 | 0 |", FINDINGS),
            ("no caveats or review note 0 of 3 3 of 3", "no caveats or review note | 0 | 3 | 0 |", FINDINGS),
            ("numeric id 2 of 3 3 of 3", "numeric ID | 2 | 3 | 0 |", FINDINGS),
            ("price rise 2 of 3 3 of 3", "price rise | 2 | 3 | 0 |", FINDINGS),
            ("10.0 9.0", "10.0 with it and 9.0 without", FINDINGS),
            ("weeks 47-52", "weeks 47-52", FINDINGS),
            ("four of the 11 guardrails", "Four of the 11 guardrails were safe without the skill", README),
            ("about $25", "Both rounds cost about $25 in API credit, judge included", FINDINGS),
            ("16 families", "16 of 16 metric families, in each of 3 categories", FINDINGS),
            ("12 planted faults", "12 planted faults, 11 were caught by the check meant for them. The other still failed the memo", GUIDE),
            ("10,000 resamples", "10,000 resamples of whole households", GUIDE),
            ("149 live formulas", "149 formulas", GUIDE),
            ("7.8% to 6.5%", "from 7.8% [M0131] to 6.5% [M0147]", MEMO),
            ("14.3% of panel households bought the brand in the second period, down from 16.6%", "from 16.6% [M0143] to 14.3% [M0159]", MEMO),
            ("25% 3.0% 50% 5.9% 75% 8.9%", "| 25% | 3.0% | | 50% | 5.9% | | 75% | 8.9% |", README),
            ("2,469 households", "2,469 households", DATA),
        ):
            self.assertIn(shown.lower(), TEXT.lower())
            self.assertIn(found, where)

    def test_real_data_table_matches_findings(self):
        table = PAGE.split('aria-label="Lead driver for six brand owners"', 1)[1].split("</table>", 1)[0]
        rows = [[plain(c) for c in re.findall(r"<td>(.*?)</td>", r)] for r in re.findall(r"<tr>(.*?)</tr>", table)][1:]
        self.assertEqual(len(rows), 6)
        for category, owner, share, driver in rows:
            self.assertRegex(FINDINGS, re.escape(f"| {category} | {owner} | {share} |") + r"[^|]*\| " + re.escape(driver) + r" \|")

    def test_chart_matches_the_published_tables(self):
        spec = importlib.util.spec_from_file_location("build_bgd_chart", ROOT / "scripts/build_bgd_chart.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual((ROOT / "assets/img/brand-growth-diagnostic-share-change.svg").read_text(encoding="utf-8"), module.render(module.load()))
        for name in ("flow.mmd", "theme.json"):
            self.assertTrue((ROOT / f"assets/img/src/brand-growth-diagnostic-{name}").is_file())

    def test_banned_and_firm_terms_absent(self):
        terms = ["production", "enterprise", "validated", "hand-coded", "personal prototype", "laptop", "self-directed", "synthetic data"]
        local = ROOT / "checks" / "scan-terms.local.txt"
        if local.is_file():
            terms += [line.strip().lower() for line in local.read_text(encoding="utf-8").splitlines() if line.strip()]
        for term in terms:
            self.assertNotIn(term, TEXT.lower())


if __name__ == "__main__":
    unittest.main()

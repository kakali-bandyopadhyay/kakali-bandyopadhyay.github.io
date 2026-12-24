from __future__ import annotations

import importlib.util
import re
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = ROOT.parent
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
FINDINGS = (REPOS / "close-recon-workbench" / "FINDINGS.md").read_text(encoding="utf-8")
DESIGN = (REPOS / "close-recon-workbench" / "DESIGN.md").read_text(encoding="utf-8")
GITHUB = "https://github.com/kakali-bandyopadhyay/"
CRW = GITHUB + "close-recon-workbench"
AFM = GITHUB + "access-flow-mining"


def grid_card(title: str) -> tuple[str, str]:
    for attrs, body in re.findall(r'<div class="card" (data-tracks="[^>]*)>(.*?)\n  </div>', INDEX, re.S):
        if f"<h3>{title}</h3>" in body:
            return attrs, body
    raise AssertionError(f"grid card not found: {title}")


def links(fragment: str) -> list[tuple[str, str]]:
    return [(label, href) for href, label in re.findall(r'<a href="([^"]+)">(.*?)</a>', fragment)]


class CloseReconCardCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        start = INDEX.index('<div class="feature-panel" data-feature-panel="operations" hidden>')
        cls.panel = INDEX[start:INDEX.index('<div class="feature-panel" data-feature-panel="transformation" hidden>')]
        cls.crw_attrs, cls.crw = grid_card("Close recon workbench")
        cls.afm_attrs, cls.afm = grid_card("Access-flow mining")

    def test_operations_panel_features_close_recon_only(self):
        self.assertEqual(self.panel.count("<h3>"), 1)
        self.assertIn("<h3>Close recon workbench: is this fund close ready to sign?</h3>", self.panel)
        for label in ("Problem", "What it does", "Evidence"):
            self.assertEqual(self.panel.count(f"<p><strong>{label}</strong> "), 1)
        self.assertEqual(re.findall(r'<span class="tag">(.*?)</span>', self.panel),
                         ["Fund operations", "Reconciliation", "Java", "Kafka", "Synthetic data"])
        self.assertEqual(links(self.panel), [("Case study", "case-studies/close-recon-workbench.html"),
                                             ("Findings", CRW + "/blob/main/FINDINGS.md"),
                                             ("Design", CRW + "/blob/main/DESIGN.md"), ("Code", CRW)])

    def test_grid_cards_tracks_and_links(self):
        self.assertEqual(self.crw_attrs, 'data-tracks="operations engineering" data-featured-track="operations"')
        self.assertEqual(self.afm_attrs, 'data-tracks="operations"')
        self.assertEqual(INDEX.count('data-featured-track="operations"'), 1)
        self.assertEqual(links(self.crw), [("Case study", "case-studies/close-recon-workbench.html"),
                                           ("Findings", CRW + "/blob/main/FINDINGS.md"), ("Code", CRW)])
        self.assertEqual(links(self.afm), [("Case study", AFM + "/blob/main/CASE_STUDY.md"),
                                           ("Findings", AFM + "/blob/main/FINDINGS.md"), ("Code", AFM)])

    def test_linked_repo_files_exist(self):
        found = re.findall(GITHUB + r'([\w-]+)/blob/main/([^"]+)', self.panel + self.crw + self.afm)
        self.assertEqual(len(found), 5)
        for repo, path in found:
            self.assertTrue((REPOS / repo / path).is_file(), f"{repo}/{path}")

    def test_card_numbers_are_in_the_source_files(self):
        pairs = (("29 day-one", "29/29 rows"), ("18 break-ageing", "18/18 rows"), ("104 sign-off", "104/104 rows"),
                 ("361 tests", "361 total, 0 failed"), ("2,422 rows for seed 42", "Seeds 42 / 7 / 1234: 2,422 / 2,562 / 2,511 labelled rows, 0 differences"))
        for shown, source in pairs:
            self.assertIn(shown, self.panel)
            self.assertIn(source, FINDINGS)
        self.assertIn("Java 25 / Spring Boot 4.1.2", self.panel)
        self.assertIn("| Java | 25 |", DESIGN)
        self.assertIn("| Spring Boot | 4.1.2 |", DESIGN)

    def test_card_image_matches_fixtures(self):
        spec = importlib.util.spec_from_file_location("build_crw_card_chart", ROOT / "scripts/build_crw_card_chart.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = module.load()
        for name, panels in module.PANELS.items():
            saved = (ROOT / f"assets/img/close-recon-workbench-{name}.svg").read_text(encoding="utf-8")
            self.assertEqual(saved, module.render(data, panels), name)
        bridge = data["bridge"]
        for value, reason in (("qty_effect", "QTY_DIFF"), ("price_effect", "PRICE_DIFF"), ("fx_effect", "FX_RATE_DIFF")):
            self.assertIn(f"{float(bridge[value]):,.2f} ({data['owners'][reason]})", self.panel)
        self.assertIn('src="assets/img/close-recon-workbench-card.svg"', self.panel)

    def test_banned_and_firm_terms_absent(self):
        text = unescape(self.panel + self.crw + self.afm).lower()
        terms = ["production", "enterprise", "validated", "hand-coded", "personal prototype", "laptop", "self-directed", "exactly-once"]
        local = ROOT / "checks" / "scan-terms.local.txt"
        terms += [line.strip().lower() for line in local.read_text(encoding="utf-8").splitlines() if line.strip()]
        for term in terms:
            self.assertNotIn(term, text, term)


if __name__ == "__main__":
    unittest.main()

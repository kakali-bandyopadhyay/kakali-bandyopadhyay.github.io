from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parent / "brand-growth-diagnostic"
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
FINDINGS = (LAB / "FINDINGS.md").read_text(encoding="utf-8")
README = (LAB / "README.md").read_text(encoding="utf-8")
REPO = "https://github.com/kakali-bandyopadhyay/brand-growth-diagnostic"


def cards() -> dict[str, tuple[str, str]]:
    found = re.findall(r'<div class="card" (data-tracks="[^>]*)>(.*?)<h3>(.*?)</h3>(.*?)\n\s*</div>', INDEX, re.S)
    return {title: (attrs, body) for attrs, _, title, body in found}


class BrandGrowthCardCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        start = INDEX.index('<div class="feature-panel" data-feature-panel="strategy" hidden>')
        cls.panel = INDEX[start:INDEX.index('<div class="feature-panel" data-feature-panel="private-markets" hidden>')]

    def test_grid_card(self):
        attrs, body = cards()["Brand growth diagnostic"]
        self.assertEqual(attrs, 'data-tracks="ai strategy" data-featured-track="strategy"')
        self.assertEqual(re.findall(r'<a href="([^"]+)">(.*?)</a>', body), [
            ("case-studies/brand-growth-diagnostic.html", "Case study"),
            (REPO + "/blob/main/FINDINGS.md", "Findings"), (REPO, "Code")])

    def test_strategy_track(self):
        self.assertEqual(INDEX.count('data-track-filter="strategy" aria-pressed="false">Strategy</button>'), 1)
        self.assertEqual(INDEX.count('data-featured-track="strategy"'), 1)
        self.assertIn('strategy: ["Strategy and commercial analysis", ', INDEX)
        on_track = {title for title, (attrs, _) in cards().items() if "strategy" in re.search(r'data-tracks="([^"]*)"', attrs)[1].split()}
        self.assertLessEqual({"Brand growth diagnostic", "Enterprise transformation delivery review", "PE value-creation and returns model",
                              "Life and protection AI: which use cases go forward, under what controls"}, on_track)
        short = (ROOT / "strategy" / "index.html").read_text(encoding="utf-8")
        self.assertIn('window.location.replace("https://kakali-bandyopadhyay.github.io/?track=strategy")', short)

    def test_panel_layout_and_links(self):
        for label in ("Problem", "What it does", "Evidence"):
            self.assertEqual(self.panel.count(f"<p><strong>{label}</strong> "), 1)
        links = re.findall(r'<a href="([^"]+)">(.*?)</a>', self.panel)
        self.assertEqual([label for _, label in links], ["Case study", "Sample memo", "Findings", "Code"])
        for href, _ in links:
            if "/blob/main/" in href:
                self.assertTrue((LAB / href.split("/blob/main/")[1]).is_file(), href)

    def test_numbers_are_in_the_source_files(self):
        body = cards()["Brand growth diagnostic"][1]
        self.assertIn("18 of 18 test runs, against 10 of 18", body)
        self.assertIn("33 of 33, against 13 of 33", body)
        for shown, found, where in (("18 of 18 runs, against 10 of 18", "| 18 of 18 | 10 of 18 |", FINDINGS),
                                    ("33 of 33, against 13 of 33", "| 33 of 33 | 13 of 33 |", FINDINGS),
                                    ("584 fell from 7.8% to 6.5%", "| Cold cereal | 584 | 7.8% to 6.5% |", FINDINGS),
                                    ("half of that household gap would be worth 5.9%", "| 50% | 5.9% |", README)):
            self.assertIn(shown, self.panel)
            self.assertIn(found, where)

    def test_card_image_matches_the_sources(self):
        spec = importlib.util.spec_from_file_location("build_bgd_card_chart", ROOT / "scripts/build_bgd_card_chart.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        saved = (ROOT / "assets/img/brand-growth-diagnostic-card.svg").read_text(encoding="utf-8")
        self.assertEqual(saved, module.render(module.chart.load(), module.results()))


if __name__ == "__main__":
    unittest.main()

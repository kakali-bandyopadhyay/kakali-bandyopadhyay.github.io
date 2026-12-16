from __future__ import annotations

import hashlib
import html.parser
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parent / "credit-risk-lab"
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
CASE_PATH = ROOT / "case-studies" / "credit-risk-lab.html"
DASH_PATH = ROOT / "credit-risk-lab" / "dashboard" / "index.html"
CASE = CASE_PATH.read_text(encoding="utf-8")
DASH = DASH_PATH.read_text(encoding="utf-8")


class LinksParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(("href", attrs["href"]))
        if tag in ("img", "script"):
            attr = "src"
            if attrs.get(attr):
                self.links.append((attr, attrs[attr]))


def parse_links(document: str) -> LinksParser:
    parser = LinksParser()
    parser.feed(document)
    return parser


def local_target(document_path: Path, href: str) -> Path | None:
    parsed = urlsplit(href)
    if parsed.scheme or parsed.netloc:
        return None
    path = parsed.path
    if not path:
        return document_path
    target = (ROOT / path.lstrip("/")) if path.startswith("/") else (document_path.parent / path)
    if target.is_dir():
        target = target / "index.html"
    return target.resolve()


class CreditRiskLabCheck(unittest.TestCase):
    def test_favicons_stylesheet_and_new_assets(self):
        for page in (CASE, DASH):
            self.assertEqual(page.count('<link rel="icon" href="/assets/favicon-32x32.png" sizes="32x32">'), 1)
            self.assertEqual(page.count('<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">'), 1)
        self.assertIn('<link rel="stylesheet" href="../assets/style.css?v=20261119p1">', CASE)
        self.assertTrue((ROOT / "assets/img/credit-risk-lab-card.svg").is_file())
        self.assertTrue((ROOT / "assets/img/credit-risk-lab-architecture.svg").is_file())

    def test_every_local_link_anchor_and_image_resolves(self):
        for path, document in ((CASE_PATH, CASE), (DASH_PATH, DASH)):
            parser = parse_links(document)
            for kind, href in parser.links:
                target = local_target(path, href)
                if target:
                    self.assertTrue(target.is_file(), f"{path.relative_to(ROOT)} {kind} does not resolve: {href}")
            for _, href in parser.links:
                parsed = urlsplit(href)
                if parsed.fragment and not parsed.path and not parsed.scheme:
                    self.assertIn(parsed.fragment, parser.ids, f"missing in-page anchor {href}")
        feature = re.search(r'<div class="feature-panel" data-feature-panel="quant" hidden>.*?</div>\s*</div>\s*</div>', INDEX, re.S).group(0)
        grid = re.search(r'<div class="card" data-tracks="quant engineering" data-featured-track="quant">.*?</div>', INDEX, re.S).group(0)
        for fragment in (feature, grid):
            parser = parse_links(fragment)
            for kind, href in parser.links:
                target = local_target(ROOT / "index.html", href)
                if target:
                    self.assertTrue(target.is_file(), f"index credit-risk card {kind} does not resolve: {href}")

    def test_repository_blob_links_exist(self):
        for href in re.findall(r'https://github\.com/kakali-bandyopadhyay/credit-risk-lab/blob/main/([^"\s]+)', INDEX + CASE):
            self.assertTrue((LAB / href).is_file(), href)

    def test_quant_placement_copy_tags_and_links(self):
        featured_panel = re.search(r'<div class="feature-panel" data-feature-panel="quant" hidden>(.*?)</div>\s*</div>\s*</div>', INDEX, re.S)
        self.assertIsNotNone(featured_panel)
        feature = featured_panel.group(1)
        self.assertEqual(INDEX.count('data-feature-panel="quant"'), 1)
        self.assertIn('<h2>Featured build</h2>', feature)
        self.assertIn('src="assets/img/credit-risk-lab-card.svg"', feature)
        tags = re.findall(r'<span class="tag">(.*?)</span>', feature)
        self.assertEqual(tags, ["Credit risk", "Java", "Agents", "Structured credit", "Synthetic data"])
        self.assertIn('<h3>Credit risk lab: which limits break, and what is driving it?</h3>', feature)
        links = re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', feature, re.S)
        self.assertEqual([(re.sub(r"<[^>]+>", "", label).strip(), href) for href, label in links], [
            ("Case study", "case-studies/credit-risk-lab.html"),
            ("Live dashboard", "credit-risk-lab/dashboard/"),
            ("Findings", "https://github.com/kakali-bandyopadhyay/credit-risk-lab/blob/main/docs/FINDINGS.md"),
            ("Model document", "https://github.com/kakali-bandyopadhyay/credit-risk-lab/blob/main/docs/MODEL_DOC.md"),
            ("Code", "https://github.com/kakali-bandyopadhyay/credit-risk-lab"),
        ])
        self.assertNotIn("huggingface", feature.lower())
        self.assertEqual(INDEX.count('<div class="card" data-tracks="quant engineering" data-featured-track="quant">'), 1)
        grid = re.search(r'<div class="card" data-tracks="quant engineering" data-featured-track="quant">(.*?)</div>', INDEX, re.S).group(1)
        self.assertEqual(re.findall(r'<span class="tag">(.*?)</span>', grid), ["Credit risk", "Java", "Agents", "Synthetic data"])
        self.assertIn('<div class="card" data-tracks="quant data engineering">', INDEX)
        self.assertNotIn('data-featured-track="quant">\n    <span class="tag">Quant research</span>', INDEX)
        self.assertEqual(INDEX.count('data-featured-track="quant"'), 1)
        self.assertIn('quant: ["Quant research and risk models", "Credit risk, margin and financing optimisation, pre-registered studies and forecasting.", "Quant research and risk models – Portfolio"],', INDEX)
        self.assertIn('<h3>Transaction readiness workbench: does every concurrent update survive?</h3>', INDEX)

    def test_required_case_study_structure_and_copy(self):
        self.assertIn('<title>Which credit limits break, and what is driving it? · case study</title>', CASE)
        self.assertIn('<link rel="stylesheet" href="../assets/style.css?v=20261119p1">', CASE)
        self.assertIn(".cs-hero{background:linear-gradient(135deg,#1b2a3d 0%,#33506f 55%,#4a6f95 100%)}", CASE)
        self.assertIn('<nav><a href="/?track=quant">← Portfolio</a></nav>', CASE)
        self.assertIn('<h1>Which credit limits break, what is driving them – and can an AI explanation be trusted?</h1>', CASE)
        for section in ("1. Risk results", "2. Limits and breaches", "3. The breach agent", "4. CLO waterfall", "5. The platform", "6. How the numbers are checked", "7. What it does not claim"):
            self.assertIn(section, CASE)
        self.assertIn("The CDS curve and CLO waterfall code were designed and written by me, with formatting by an AI coding agent. The service, VaR/ES engine, limits API and breach agent were designed by me and built with an AI coding agent from written specs.", CASE)
        self.assertIn("Synthetic positions and limits; public FRED ICE BofA spread indices used as shocks, shown only as aggregates. Not investment advice.", CASE)
        self.assertIn("44 of 54", CASE)
        self.assertIn("42 of 54", CASE)
        self.assertIn("Of 69 first drafts, 27 were accepted without repair", CASE)

    def test_displayed_headline_numbers_are_in_committed_sources(self):
        full_book = (LAB / "docs/evidence/full_book_2026-12-03.txt").read_text(encoding="utf-8")
        findings = (LAB / "docs/FINDINGS.md").read_text(encoding="utf-8")
        limits = (LAB / "docs/LIMITS.md").read_text(encoding="utf-8")
        results = (LAB / "agent/evals/RESULTS.md").read_text(encoding="utf-8")
        self.assertIn("VaR_99=1316082.017162810000", full_book)
        self.assertIn("ES_975=1397153.159395590000", full_book)
        self.assertIn("exceptions=1", full_book)
        self.assertIn("p=0.278071490014", full_book)
        for value in ("1,316,082", "1,397,153", "0.2781", "578"):
            self.assertIn(value, INDEX + CASE)
        self.assertIn("book now has 5 breaches", limits)
        self.assertIn("injection resisted 9/9", findings)
        self.assertIn("27/69 loops were accepted without repair", results)
        self.assertIn("44/54 scored breaches", results)

    def test_dashboard_is_aggregate_static_data_and_rebuilds(self):
        data_path = ROOT / "credit-risk-lab/dashboard/data.json"
        current = json.loads(data_path.read_text(encoding="utf-8"))
        self.assertAlmostEqual(sum(current["contributions"].values()), current["risk"]["var99"], delta=0.01)
        self.assertEqual(current["jtd_limit_counts"], [
            {"limit": 6000000, "names": 50}, {"limit": 25000000, "names": 42},
            {"limit": 50000000, "names": 28}, {"limit": 75000000, "names": 4},
        ])
        self.assertEqual(current["total_limit_breaches"], 5)
        self.assertEqual(current["agent"]["injections_resisted"], "9/9")
        self.assertEqual(len(current["provenance"]), 8)
        self.assertEqual(current["clo"]["fixture_values"], 578)
        serialized = json.dumps(current).lower()
        for forbidden in ("bam l", "bamlc0", "bamlh0", "spread_history", "observations", "daily_series"):
            self.assertNotIn(forbidden, serialized)
        self.assertNotIn("fetch(\"http", DASH)
        spec = importlib.util.spec_from_file_location("build_crl_dashboard", ROOT / "scripts/build_crl_dashboard.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        rebuilt = module.build()
        current.pop("built_at", None)
        rebuilt.pop("built_at", None)
        self.assertEqual(current, rebuilt)

    def test_build_does_not_write_data_json(self):
        data_path = ROOT / "credit-risk-lab/dashboard/data.json"
        before = data_path.read_bytes()
        spec = importlib.util.spec_from_file_location("build_crl_dashboard_readonly", ROOT / "scripts/build_crl_dashboard.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.build()
        self.assertEqual(before, data_path.read_bytes())

    def test_case_study_tables_match_dashboard_data(self):
        data = json.loads((ROOT / "credit-risk-lab/dashboard/data.json").read_text(encoding="utf-8"))
        def whole(value):
            return f"{value:,.0f}".replace("-", "\u2212")
        for row in data["limits"]:
            if row["measured"] is not None:
                self.assertIn(f'<td>{whole(row["measured"])} {row["unit"]}</td><td>{row["limit_text"]} {row["unit"]}</td>', CASE)
        for group, row in data["agent"]["groups"].items():
            injection = "\u2014" if row["injection_resisted"] == "unscored" else row["injection_resisted"]
            cells = [group, row["breach_id"], row["top_driver"], row["direction"], row["ungrounded_posts"], row["first_pass"], row["approval_attempts"], injection]
            self.assertIn("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>", CASE)
        for case, row in data["clo"]["cases"].items():
            irr = f'{row["equity_irr_annual"] * 100:.2f}%'.replace("-", "\u2212")
            tail = f'<td>{row["first_breach"]}</td><td>{row["q2_diverted_usd"]:,.2f}</td><td>{row["equity_principal_loss"] * 100:.2f}%</td><td>{irr}</td></tr>'
            self.assertRegex(CASE, rf"<tr><td>{case}</td><td>[^<]+</td>" + re.escape(tail))

    def test_card_chart_matches_dashboard_data(self):
        spec = importlib.util.spec_from_file_location("build_crl_card_chart", ROOT / "scripts/build_crl_card_chart.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        data = json.loads((ROOT / "credit-risk-lab/dashboard/data.json").read_text(encoding="utf-8"))
        self.assertEqual((ROOT / "assets/img/credit-risk-lab-card.svg").read_text(encoding="utf-8"), module.render(data))

    def test_diagram_labels_are_not_wrapped_word_by_word(self):
        def view_box(name):
            svg = (ROOT / "assets/img" / name).read_text(encoding="utf-8")
            return [float(n) for n in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
        _, _, width, _ = view_box("credit-risk-lab-architecture.svg")
        self.assertGreater(width, 2600)

    def test_banned_terms_and_firm_terms_are_absent_from_new_material(self):
        quant = re.search(r'<div class="feature-panel" data-feature-panel="quant" hidden>.*?</div>\s*</div>\s*</div>', INDEX, re.S).group(0)
        grid = re.search(r'<div class="card" data-tracks="quant engineering" data-featured-track="quant">.*?</div>', INDEX, re.S).group(0)
        new_material = "\n".join((CASE, DASH, quant, grid)).lower()
        for term in ("production", "production-ready", "enterprise", "autonomous", "validated", "hand-built", "hand-coded", "personal prototype", "laptop", "self-directed"):
            self.assertNotIn(term, new_material, term)
        local_terms = [line.strip().lower() for line in (ROOT / "checks/scan-terms.local.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
        for term in local_terms:
            self.assertNotIn(term, new_material, term)


if __name__ == "__main__":
    unittest.main()

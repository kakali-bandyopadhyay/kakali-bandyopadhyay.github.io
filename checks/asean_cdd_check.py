from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import importlib.util
import re
import unittest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent / "asean-packaged-food-cdd"
PAGE_PATH = ROOT / "case-studies" / "asean-packaged-food-cdd.html"
PAGE = PAGE_PATH.read_text(encoding="utf-8")
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
REFERENCE = (ROOT / "case-studies" / "credit-risk-lab.html").read_text(encoding="utf-8")

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]; self.link_text=[]; self.current_link=None; self.images=[]; self.icons=[]; self.h1=[]; self.text=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="a" and a.get("href"):
            self.links.append(a["href"]); self.current_link=True
        if tag=="img": self.images.append((a.get("src", ""),a.get("alt", "")))
        if tag=="link" and a.get("rel") in ("icon","apple-touch-icon"): self.icons.append((a.get("rel"),a.get("href")))
        if tag=="h1": self._h1=True
    def handle_endtag(self,tag):
        if tag=="a": self.current_link=None
        if tag=="h1": self._h1=False
    def handle_data(self,data):
        self.text.append(data)
        if getattr(self,"_h1",False): self.h1.append(data)

class AseanCDDCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parsed=PageParser(); cls.parsed.feed(PAGE)
        cls.wb=load_workbook(PROJECT/"model"/"cdd_model.xlsx",data_only=True,read_only=True)
        cls.check_rows=sum(1 for r in cls.wb["Checks"].iter_rows(values_only=True) if any(v is not None for v in r))-1
        cls.visible=" ".join(cls.parsed.text)
    def test_workbook_figures_match_page(self):
        sizes=self.wb["Sizing_TopDown"]
        market=sum(r[7] for r in sizes.iter_rows(min_row=2,values_only=True) if r[1]==2025)
        self.assertIn(f"USD {market/1000:.1f}bn",PAGE)
        target=self.wb["Target"]
        shares={(r[1],r[2]):r[3] for r in target.iter_rows(min_row=2,values_only=True) if r[0]=="total"}
        for country,year,value in [("MY",2021,shares[("MY",2021)]),("MY",2025,shares[("MY",2025)]),("SG",2021,shares[("SG",2021)]),("SG",2025,shares[("SG",2025)])]:
            self.assertIn(f"{value:.2%}",PAGE)
        seg=self.wb["Segments"]
        bakery=sum(r[3] for r in seg.iter_rows(min_row=2,values_only=True) if r[1]=="bakery_breakfast")
        self.assertIn(f"USD {bakery:.1f}m",PAGE)
        promo=self.wb["Promo_Summary"]
        events=sum(r[1] for r in promo.iter_rows(min_row=2,max_row=7,values_only=True))
        loses=sum(r[1]*r[2] for r in promo.iter_rows(min_row=2,max_row=7,values_only=True))/events
        self.assertIn(f"{loses:.1%}",PAGE)
        self.assertIn(f"{events:,}",PAGE)
        for name in ["asean-packaged-food-cdd-share.svg","asean-packaged-food-cdd-bridge.svg"]:
            svg=(ROOT/"assets"/"img"/name).read_text(encoding="utf-8")
            self.assertIn("<text",svg)
        # The plotted chart labels are checked against the same live workbook rows.
        share_svg=(ROOT/"assets"/"img"/"asean-packaged-food-cdd-share.svg").read_text(encoding="utf-8")
        for r in self.wb["Target"].iter_rows(values_only=True):
            if r[0] in ("dairy","snacks_confectionery","noodles_convenience","sauces_condiments","bakery_breakfast") and r[1]=="MY" and r[2]==2025:
                self.assertIn(f"{r[4]*100:.1f}%",share_svg)
                self.assertIn(f"{r[5]*100:.1f}%",share_svg)
        risks=self.wb["Risks"]
        risk_rows=list(risks.iter_rows(values_only=True))
        outside=next(r for r in risk_rows if r[0]=="Trade spend outside panel")
        self.assertIn(f"{outside[1]:.1%}",PAGE)
        self.assertIn(f"{outside[2]:.1%}",PAGE)
        target_ebitda=next(r[7] for r in self.wb["Target"].iter_rows(values_only=True) if r[0]=="USD total" and r[1]=="Both" and r[2]==2025)
        self.assertIn(f"USD {target_ebitda:.1f}m",PAGE)
        bridge=self.wb["Value_Bridge"]
        data={r[0]:r[1:] for r in bridge.iter_rows(values_only=True) if isinstance(r[0],str)}
        self.assertIn(f"{data['Net uplift'][1]:.3f}",PAGE)
        self.assertIn(f"{data['Value added'][1]:.3f}",PAGE)
        for row in ["Net uplift","Run-rate EBITDA","Value added"]:
            for v in data[row][:3]: self.assertIn(f"{v:.3f}",PAGE)
        self.assertEqual(self.check_rows,301)
        self.assertIn("301 Checks rows pass",PAGE)
    def test_share_text_matches_the_workbook(self):
        growth={r[0]:(r[4],r[5]) for r in self.wb["Target"].iter_rows(values_only=True) if r[1]=="MY" and r[2]==2025 and r[0]!="total"}
        slower={k for k,(target,market) in growth.items() if target<market}
        self.assertEqual(slower,{"noodles_convenience","sauces_condiments","bakery_breakfast"})
        self.assertGreater(min(growth[k][1] for k in slower),max(v[1] for k,v in growth.items() if k not in slower))
        self.assertIn("grows faster than the market in dairy and snacks",self.parsed.images[0][1])
    def test_plan_chart_matches_the_workbook(self):
        spec=importlib.util.spec_from_file_location("plan_chart",ROOT/"scripts"/"build_asean_cdd_plan_chart.py")
        module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        saved=(ROOT/"assets"/"img"/"asean-packaged-food-cdd-bridge.svg").read_text(encoding="utf-8")
        self.assertEqual(saved,module.render(module.load()))
    def test_assets_links_icons_and_styles(self):
        expected_icons=[]
        for tag in re.findall(r"<link\b[^>]*>",REFERENCE,re.I):
            if re.search(r'rel=[\"\'](?:icon|apple-touch-icon)',tag):
                expected_icons.append((re.search(r'rel=[\"\']([^\"\']+)',tag).group(1),re.search(r'href=[\"\']([^\"\']+)',tag).group(1)))
        self.assertEqual(self.parsed.icons,expected_icons)
        stylesheet=re.search(r'<link rel="stylesheet" href="([^"]+)"',PAGE).group(1)
        self.assertEqual(stylesheet,re.search(r'<link rel="stylesheet" href="([^"]+)"',INDEX).group(1).replace("assets/style.css","../assets/style.css"))
        for href in self.parsed.links:
            if href.startswith("https://github.com/kakali-bandyopadhyay/asean-packaged-food-cdd"):
                self.assertTrue(href in ("https://github.com/kakali-bandyopadhyay/asean-packaged-food-cdd",) or href.startswith("https://github.com/kakali-bandyopadhyay/asean-packaged-food-cdd/"))
            elif not re.match(r"^[a-z]+://|^/",href):
                self.assertTrue((PAGE_PATH.parent/href.split("#",1)[0]).resolve().exists(),href)
        for src,alt in self.parsed.images:
            self.assertTrue(alt.strip()); self.assertTrue((PAGE_PATH.parent/src).resolve().exists())
        self.assertIn("font-size:28px",PAGE); self.assertIn(".cs-main{font-size:15px}",PAGE); self.assertIn(".cs-main h2{font-size:19px}",PAGE)
    def test_card_and_scope_text(self):
        card_pos=INDEX.index("Packaged-food commercial due diligence")
        grid_pos=INDEX.index('<h2 id="other-builds">More builds</h2>')
        grid_start=INDEX.index('<div class="grid">',grid_pos)
        self.assertGreater(card_pos,grid_start)
        self.assertLess(INDEX.index("PE value-creation and returns model",grid_start),card_pos)
        card=INDEX[card_pos-400:card_pos+650]
        self.assertIn('data-tracks="private-markets m-and-a strategy"',card)
        self.assertNotIn("data-featured-track",card)
        for value in ["Commercial diligence","Synthetic data","Case study","One-page summary","asean-packaged-food-cdd-one-pager.pdf"]: self.assertIn(value,card)
        private_terms=(ROOT/"checks"/"scan-terms.local.txt").read_text(encoding="utf-8").splitlines()
        new_text=PAGE+card
        for term in private_terms:
            term=term.strip()
            if term: self.assertNotRegex(new_text,re.compile(re.escape(term),re.I))
        for f in ["assets/img/asean-packaged-food-cdd-share.svg","assets/img/asean-packaged-food-cdd-bridge.svg","assets/asean-packaged-food-cdd-one-pager.pdf"]: self.assertTrue((ROOT/f).is_file())

if __name__=="__main__": unittest.main(verbosity=2)



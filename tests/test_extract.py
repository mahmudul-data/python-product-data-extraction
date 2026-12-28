"""Run with: python -m unittest"""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import extract as x

class Parsing(unittest.TestCase):
    def test_prices(self):
        for text, want in {"$1,234.50": 1234.5, "1 234,50 USD": 1234.5, "$28.00": 28, "27,95 USD": 27.95, "$1,200": 1200, "Price on request": None, "": None}.items():
            with self.subTest(text): self.assertEqual(x.parse_price(text), want)
    def test_weight(self): self.assertEqual([x.parse_weight(t) for t in ("1.25 kg", "80 g", "heavy")], [1250, 80, None])
    def test_product_with_missing_parts(self):
        p = x.parse_product("<h1 class=name>Mug</h1><p class=stock>Sold out</p>", "u"); self.assertEqual((p.name, p.price, p.stock, p.rating), ("Mug", None, 0, None)); self.assertIn("sku missing", x.problems(p))

class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.srv, cls.url = x.serve(ROOT / "sample_site"); cls.f = x.Fetcher(cls.url, 0)
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()
    def test_robots(self):
        with self.assertRaises(PermissionError): self.f.get(self.url.replace("index.html", "private/list.html"))
    def test_other_host(self):
        with self.assertRaises(ValueError): self.f.get("http://other.example/")

class WholeRun(unittest.TestCase):
    def test_equals_the_source_data(self):
        with tempfile.TemporaryDirectory() as d:
            got, info = x.main(["--demo", "--out", d]); want = json.loads((ROOT / "tests/expected.json").read_text(encoding="utf8"))
            self.assertEqual(len(got), len(want)); self.assertEqual((info["repeated"], info["failed"]), (1, []))
            for g, w in zip(got, want):
                for k, v in w.items(): self.assertEqual(getattr(g, k), v, (w["sku"], k))
            import openpyxl
            wb = openpyxl.load_workbook(Path(d) / "products.xlsx", data_only=True); ws = wb["Products"]
            self.assertEqual(sum(r[4] or 0 for r in ws.iter_rows(min_row=5, values_only=True)), sum(p["price"] or 0 for p in want)); self.assertEqual(wb["To check"].max_row, 4 + sum(p["price"] is None for p in want))

if __name__ == "__main__": unittest.main()

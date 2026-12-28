"""Collects product data from a shop: follows the list pages, opens every product, checks the values, writes Excel, CSV and a report.

    python extract.py --demo                       starts the sample shop on this computer and reads it
    python extract.py http://localhost:8000/       reads a running copy of the sample shop

Before you point a script like this at a website, make sure that you are allowed to: read its terms and ask for permission or an API.
The script follows robots.txt, waits between requests and stays on one host.
"""
from __future__ import annotations
import argparse, csv, functools, http.server, re, threading, time
from collections import Counter
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

AGENT = "product-extractor-sample/1.0"

@dataclass
class Product:
    sku: str; name: str; brand: str; category: str; price: float | None; old_price: float | None; stock: int | None; rating: float | None; weight_g: int | None; url: str

def parse_price(text: str) -> float | None:
    """'$1,234.50' and '1 234,50 USD' -> 1234.5, text without a number -> None"""
    t = re.sub(r"[^\d.,]", "", text or "")
    if not re.search(r"\d", t): return None
    if re.search(r",\d{1,2}$", t): t = t.replace(".", "").replace(",", ".")
    return round(float(t.replace(",", "")), 2)

def parse_weight(text: str) -> int | None:
    m = re.fullmatch(r"\s*([\d.]+)\s*(kg|g)\s*", text or "")
    return round(float(m[1]) * (1000 if m[2] == "kg" else 1)) if m else None

def parse_list(html: str, url: str) -> tuple[list[str], str | None]:
    s = BeautifulSoup(html, "html.parser"); nxt = s.select_one('a[rel~="next"]')
    return [urljoin(url, a["href"]) for a in s.select(".card a[href]")], urljoin(url, nxt["href"]) if nxt else None

def parse_product(html: str, url: str) -> Product:
    s = BeautifulSoup(html, "html.parser"); text = lambda q: e.get_text(" ", strip=True) if (e := s.select_one(q)) else ""
    spec = {r.th.get_text(strip=True): r.td.get_text(strip=True) for r in s.select("table tr") if r.th and r.td}
    stock = text(".stock"); m = re.search(r"\d+", stock); rating = re.match(r"[\d.]+", spec.get("Rating", ""))
    return Product(spec.get("SKU", ""), text(".name"), spec.get("Brand", ""), text(".cat"), parse_price(text(".price")), parse_price(text(".old")),
                   0 if "sold out" in stock.lower() else int(m[0]) if m else None, float(rating[0]) if rating else None, parse_weight(spec.get("Weight", "")), url)

class Fetcher:
    """Polite downloads: robots.txt, one host, a pause between requests, a few retries."""
    def __init__(self, start: str, pause: float = 1.0):
        self.host = urlparse(start).netloc; self.http = requests.Session(); self.http.headers["User-Agent"] = AGENT; self.count = 0; self.last = 0.0
        self.robots = RobotFileParser(); r = self.http.get(urljoin(start, "/robots.txt"), timeout=15)
        self.robots.parse(r.text.splitlines() if r.ok else []); self.pause = max(pause, float(self.robots.crawl_delay(AGENT) or 0))
    def get(self, url: str) -> str:
        if urlparse(url).netloc != self.host: raise ValueError(f"other host: {url}")
        if not self.robots.can_fetch(AGENT, url): raise PermissionError(f"robots.txt does not allow {url}")
        for attempt in range(3):
            time.sleep(max(0, self.last + self.pause * (attempt * 4 + 1) - time.monotonic())); self.last = time.monotonic()
            try:
                r = self.http.get(url, timeout=15); self.count += 1
                if r.status_code < 500 and r.status_code != 429: r.raise_for_status(); r.encoding = "utf-8"; return r.text
            except (requests.ConnectionError, requests.Timeout): pass
        raise RuntimeError(f"no answer after 3 tries: {url}")

def crawl(start: str, fetch: Fetcher, max_pages: int = 200):
    links, seen, url, repeated = [], set(), start, 0
    while url and url not in seen and len(seen) < max_pages:
        seen.add(url); found, url = parse_list(fetch.get(url), url)
        for f in found:
            if f in links: repeated += 1
            else: links.append(f)
    products, failed = [], []
    for link in links:
        try: products.append(parse_product(fetch.get(link), link))
        except Exception as e: failed.append((link, str(e)))
    return products, dict(list_pages=len(seen), repeated=repeated, failed=failed, requests=fetch.count)

def problems(p: Product) -> list[str]:
    out = [f"{k} missing" for k in ("sku", "name", "category") if not getattr(p, k)]
    if p.price is None: out.append("no price on the page")
    if p.stock is None: out.append("stock not readable")
    if p.price is not None and p.old_price is not None and p.old_price <= p.price: out.append("old price is not higher")
    return out

def write_excel(products, path):
    import xlsxwriter
    from xlsxwriter.utility import xl_rowcol_to_cell as at
    wb = xlsxwriter.Workbook(str(path)); wb.set_properties({"title": "Product data", "author": "Mahmudul Alam", "comments": "Sample project - fictional data"})
    F = lambda **k: wb.add_format(dict(font_name="Calibri", valign="vcenter", **k)); head = F(bold=True, bg_color="#0F9D8A", font_color="white", border=1, border_color="#D9E1E7")
    title, sub = F(bold=True, font_size=16, bg_color="#12263A", font_color="white"), F(bg_color="#12263A", font_color="#BFE5DF"); body, money, bad = F(border=1, border_color="#D9E1E7"), F(border=1, border_color="#D9E1E7", num_format="#,##0.00"), F(border=1, border_color="#D9E1E7", bg_color="#FCE9D2")
    def sheet(name, text, cols, widths):
        ws = wb.add_worksheet(name); ws.hide_gridlines(2); ws.merge_range(0, 0, 0, len(cols) - 1, "  " + text, title); ws.merge_range(1, 0, 1, len(cols) - 1, "   Sample project - fictional data", sub); ws.set_row(0, 28); ws.set_row(1, 18)
        for i, (c, w) in enumerate(zip(cols, widths)): ws.write(3, i, c, head); ws.set_column(i, i, w)
        ws.freeze_panes(4, 0); ws.set_landscape(); ws.fit_to_pages(1, 0); return ws
    cols = ["SKU", "Name", "Brand", "Category", "Price", "Old price", "Stock", "Rating", "Weight g", "Page"]; ws = sheet("Products", "Product data", cols, [10, 32, 12, 12, 10, 10, 8, 8, 10, 46])
    for r, p in enumerate(products, 4):
        for c, f in enumerate(fields(p)):
            v = getattr(p, f.name)
            if v is None: ws.write_blank(r, c, None, bad if f.name == "price" else body)
            elif f.name == "url": ws.write_string(r, c, urlparse(v).path, body)
            else: ws.write(r, c, v, money if "price" in f.name else body)
    end = 4 + len(products); ws.autofilter(3, 0, end - 1, len(cols) - 1)
    cats = sorted({p.category for p in products}); s = sheet("By category", "Summary by category", ["Category", "Products", "With price", "Average price", "Lowest", "Highest", "Sold out"], [16, 11, 11, 14, 11, 11, 11])
    for r, c in enumerate(cats, 4):
        g = [p for p in products if p.category == c]; pr = [p.price for p in g if p.price is not None]; k, cat, price = at(r, 0), f"Products!$D$5:$D${end}", f"Products!$E$5:$E${end}"; s.write(r, 0, c, body)
        s.write_formula(r, 1, f"=COUNTIF({cat},{k})", body, len(g)); s.write_formula(r, 2, f'=COUNTIFS({cat},{k},{price},">0")', body, len(pr)); s.write_formula(r, 3, f"=AVERAGEIFS({price},{cat},{k})", money, sum(pr) / len(pr))
        s.write_formula(r, 4, f"=SUMPRODUCT(MIN(({cat}<>{k})*1E9+({price}=0)*1E9+{price}))", money, min(pr)); s.write_formula(r, 5, f"=SUMPRODUCT(MAX(({cat}={k})*{price}))", money, max(pr)); s.write_formula(r, 6, f"=COUNTIFS({cat},{k},Products!$G$5:$G${end},0)", body, sum(p.stock == 0 for p in g))
    q = sheet("To check", "Rows that need a look", ["SKU", "Name", "Problem"], [12, 34, 40]); rows = [(p.sku, p.name, "; ".join(x)) for p in products if (x := problems(p))]
    for r, row in enumerate(rows, 4): [q.write(r, c, v, body) for c, v in enumerate(row)]
    wb.close(); return rows

def report(products, info, check, seconds):
    cats = Counter(p.category for p in products); priced = [p for p in products if p.price is not None]
    table = "\n".join(f"| {c} | {n} | ${sum(p.price for p in priced if p.category == c) / max(1, sum(p.category == c for p in priced)):,.2f} | {sum(p.stock == 0 for p in products if p.category == c)} |" for c, n in sorted(cats.items()))
    return f"""# Extraction report

**Sample project - fictional data**

- {len(products)} products from {info['list_pages']} list pages, {info['requests']} page requests in {seconds:.0f} seconds
- {info['repeated']} repeated listing skipped, {len(info['failed'])} pages failed
- {sum(p.stock == 0 for p in products)} products are sold out, {sum(p.old_price is not None for p in products)} have a reduced price

| Category | Products | Average price | Sold out |
|---|---|---|---|
{table}

## To check
""" + ("\n".join(f"- {s} {n}: {w}" for s, n, w in check) or "Nothing.") + "\n\nMissing values are left empty in the Excel file. Nothing was filled in by guessing.\n"

def serve(folder: Path):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder))); threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/index.html"

def main(argv=None):
    a = argparse.ArgumentParser(description="Collect product data into Excel"); a.add_argument("url", nargs="?"); a.add_argument("--demo", action="store_true"); a.add_argument("--out", default="output"); a.add_argument("--pause", type=float, default=None, help="seconds between requests"); o = a.parse_args(argv)
    if not o.url and not o.demo: a.error("give an address or use --demo")
    srv = None
    if o.demo: srv, o.url = serve(Path(__file__).parent / "sample_site")
    t = time.monotonic(); products, info = crawl(o.url, Fetcher(o.url, o.pause if o.pause is not None else 0.02 if o.demo else 1.0)); seconds = time.monotonic() - t
    if srv: srv.shutdown()
    products.sort(key=lambda p: p.sku); out = Path(o.out); out.mkdir(exist_ok=True); check = write_excel(products, out / "products.xlsx")
    with open(out / "products.csv", "w", newline="", encoding="utf-8-sig") as f: w = csv.DictWriter(f, [x.name for x in fields(Product)]); w.writeheader(); w.writerows(dict(asdict(p), url=urlparse(p.url).path) for p in products)
    (out / "REPORT.md").write_text(report(products, info, check, seconds), encoding="utf8"); print(f"{len(products)} products, {len(check)} to check, {len(info['failed'])} failed"); return products, info

if __name__ == "__main__": main()

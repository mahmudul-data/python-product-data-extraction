"""Builds the small sample shop that the extractor reads. The shop, its products and prices are made up.
It has the problems real shops have: several pages, sold out items, missing prices, two number formats and a product listed twice."""
import html, json, random, shutil
from pathlib import Path
SITE = Path(__file__).parent / "sample_site"
KIND = {"Tents": ["Ridge Tent", "Dome Tent", "Tarp Shelter", "Tunnel Tent"], "Sleeping": ["Down Sleeping Bag", "Summer Sleeping Bag", "Foam Mat", "Air Mat", "Camp Pillow"],
        "Cooking": ["Gas Stove", "Steel Pot Set", "Enamel Mug", "Folding Kettle", "Spork Pack"], "Light": ["Head Torch", "Camp Lantern", "Clip Light"], "Bags": ["Day Pack 20 L", "Trail Pack 45 L", "Dry Bag 10 L"]}
BRAND = ["Fjordline", "Oakpath", "Kestrel", "Lowtide"]
BASE = {"Tents": 160, "Sleeping": 60, "Cooking": 28, "Light": 24, "Bags": 70}

def products():
    r = random.Random(33); out = []
    for cat, names in KIND.items():
        for n in names:
            for b in r.sample(BRAND, 2):
                i = len(out) + 1; price = round(BASE[cat] * r.uniform(.5, 1.7)) - .05 * r.choice([0, 1])
                out.append(dict(sku=f"CG-{i:03d}", name=f"{b} {n}", brand=b, category=cat, price=round(price, 2), old_price=round(price * 1.25, 2) if r.random() < .2 else None,
                                stock=0 if r.random() < .15 else r.randint(1, 60), rating=round(r.uniform(3.2, 5), 1) if r.random() < .85 else None, weight_g=r.randint(8, 320) * 10))
    for i in (6, 27): out[i]["price"] = None; out[i]["old_price"] = None
    return out
def money(p, i):
    if p is None: return "Price on request"
    return f"${p:,.2f}" if i % 3 else f"{p:,.2f}".replace(",", " ").replace(".", ",") + " USD"
def page(title, body, depth=""): return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title} | Campground Supply</title><link rel="stylesheet" href="{depth}style.css"></head><body><p class="sample">Sample project - fictional shop</p><header><a href="{depth}index.html">Campground Supply</a></header><main>{body}</main><footer>This shop does not exist. It was made as practice material for a data extraction script.</footer></body></html>'
def build():
    if SITE.exists(): shutil.rmtree(SITE)
    (SITE / "product").mkdir(parents=True); ps = products(); order = list(range(len(ps))); random.Random(5).shuffle(order); order.insert(21, order[3])      # one product appears twice
    per = 9; pages = [order[i:i + per] for i in range(0, len(order), per)]; name = lambda n: "index.html" if n == 0 else f"page-{n+1}.html"
    for n, ids in enumerate(pages):
        cards = "".join(f'<li class="card"><a href="product/{ps[i]["sku"].lower()}.html">{html.escape(ps[i]["name"])}</a><span class="cat">{ps[i]["category"]}</span><span class="price">{money(ps[i]["price"], i)}</span></li>' for i in ids)
        nav = "".join(f'<a href="{name(k)}"{" aria-current=page" if k == n else ""}>{k+1}</a>' for k in range(len(pages))) + (f'<a rel="next" href="{name(n+1)}">Next</a>' if n + 1 < len(pages) else "")
        (SITE / name(n)).write_text(page("All products", f'<h1>All products</h1><ul class="grid">{cards}</ul><nav class="pages">{nav}</nav>'), encoding="utf8")
    for i, p in enumerate(ps):
        old = f'<s class="old">{money(p["old_price"], i)}</s>' if p["old_price"] else ""
        rows = [("SKU", p["sku"]), ("Brand", p["brand"]), ("Weight", f'{p["weight_g"]/1000:.2f} kg' if p["weight_g"] >= 1000 else f'{p["weight_g"]} g')] + ([("Rating", f'{p["rating"]} / 5')] if p["rating"] else [])
        body = f'<nav class="crumb"><a href="../index.html">All products</a> / <span class="cat">{p["category"]}</span></nav><h1 class="name">{html.escape(p["name"])}</h1><p class="price">{money(p["price"], i)}</p>{old}<p class="stock">{"Sold out" if not p["stock"] else f"In stock: {p["stock"]}"}</p><table>{"".join(f"<tr><th>{a}</th><td>{b}</td></tr>" for a, b in rows)}</table>'
        (SITE / "product" / f'{p["sku"].lower()}.html').write_text(page(p["name"], body, "../"), encoding="utf8")
    (SITE / "robots.txt").write_text("User-agent: *\nDisallow: /private/\n")
    (SITE / "style.css").write_text("*{box-sizing:border-box}body{margin:0;font:17px/1.5 system-ui,sans-serif;color:#22301F;background:#F3F5EC}.sample{margin:0;background:#22301F;color:#fff;text-align:center;font-size:14px;padding:5px}header{background:#DDE5C6;padding:18px 24px}header a{font-weight:800;font-size:22px;color:inherit;text-decoration:none}main{max-width:1040px;margin:0 auto;padding:24px}.grid{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}.card{background:#fff;padding:18px;border-radius:10px;display:grid;gap:4px}.card a{font-weight:700;color:#2D5A27}.cat{color:#5B6853}.price{font-size:20px;font-weight:700}.pages{display:flex;gap:8px;margin:20px 0}.pages a{padding:8px 14px;background:#fff;border-radius:8px;color:inherit;text-decoration:none}.pages a[aria-current]{background:#2D5A27;color:#fff}th{text-align:left;padding:6px 30px 6px 0;font-weight:400;color:#5B6853}.old{color:#5B6853}footer{padding:24px;text-align:center;color:#5B6853}")
    (Path(__file__).parent / "tests" / "expected.json").write_text(json.dumps(ps, indent=1), encoding="utf8"); return ps, len(pages)
if __name__ == "__main__": p, n = build(); print(len(p), "products on", n, "list pages")

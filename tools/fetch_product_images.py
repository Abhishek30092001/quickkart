"""Downloads real product packshots from Open Food Facts (openfoodfacts.org) into frontend/img/.

Open Food Facts is a free, crowd-sourced database; its images are licensed CC BY-SA, so we keep an
ATTRIBUTION.md next to them and credit it in the UI footer. Polite usage: identifying User-Agent,
~1 request/second, results cached on disk (re-running skips files that already exist).

    python tools/fetch_product_images.py            # fetch what is missing
    python tools/fetch_product_images.py --force    # refetch everything
Products with no confident match keep their generated SVG illustration.
"""
import json
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.scrapers.catalog_data import CATALOG  # noqa: E402

OUT = ROOT / "frontend" / "public" / "static" / "img"
UA = "bpower-catalog-builder/1.0 (demo project; image fetch)"
API = "https://world.openfoodfacts.org/cgi/search.pl"
FIELDS = "code,product_name,brands,quantity,image_front_url,countries_tags"
slug = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
norm = lambda t: re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def search(client, query):
    for attempt in range(4):
        try:
            r = client.get(API, params={"search_terms": query, "search_simple": 1, "action": "process", "json": 1,
                                        "page_size": 15, "fields": FIELDS})
            if r.status_code == 200:
                return r.json().get("products", [])
        except (httpx.HTTPError, json.JSONDecodeError):
            pass
        time.sleep(2 + attempt * 2)
    return []


def score(p, title, query):
    if not p.get("image_front_url"):
        return -1
    brand_word = norm(title.split()[0])
    hay = norm(f"{p.get('brands')} {p.get('product_name')}")
    if brand_word not in hay:
        return -1
    s = 3
    qty = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b", title.lower())
    if qty and qty.group(1) in (p.get("quantity") or "").lower().replace(",", ""):
        s += 3
    if "en:india" in (p.get("countries_tags") or []):
        s += 2
    words = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2]
    s += sum(w in norm(p.get("product_name")) for w in words) * 0.7
    return s


def main(force=False):
    OUT.mkdir(parents=True, exist_ok=True)
    attribution, misses = [], []
    with httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as client:
        for title, _cat, _mrp, query in CATALOG:
            name = slug(title)
            have = next((f for f in OUT.glob(name + ".*") if f.suffix in (".jpg", ".png", ".webp")), None)
            if have and not force:
                continue
            time.sleep(1.1)
            cands = sorted(((score(p, title, query), p) for p in search(client, query)), key=lambda x: -x[0])
            if not cands or cands[0][0] < 4:
                misses.append(title)
                print("MISS ", title)
                continue
            sc, best = cands[0]
            img = None
            for attempt in range(3):
                try:
                    img = client.get(best["image_front_url"])
                    if img.status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(2 + attempt * 2)
            if img is None or img.status_code != 200:
                misses.append(title)
                print("FAIL ", title, "(download)")
                continue
            ext = Path(best["image_front_url"].split("?")[0]).suffix.lower() or ".jpg"
            (OUT / f"{name}{ext}").write_bytes(img.content)
            attribution.append(f"- {title} — {best.get('brands')} / {best.get('product_name')} — https://world.openfoodfacts.org/product/{best['code']}")
            print(f"ok   {title}  <- {best.get('product_name')!r} ({sc:.1f})")
    if attribution:
        f = OUT / "ATTRIBUTION.md"
        old = f.read_text(encoding="utf-8") if f.exists() else ""
        head = ("# Image attribution\n\nProduct photos come from [Open Food Facts](https://world.openfoodfacts.org) "
                "contributors and are licensed CC BY-SA 3.0. Source per image:\n\n")
        body = old.split("\n\n", 2)[-1] if old else ""
        f.write_text(head + body.rstrip() + ("\n" if body else "") + "\n".join(attribution) + "\n", encoding="utf-8")
    print(f"\n{len(misses)} without a match (generated illustration used): {misses}")


if __name__ == "__main__":
    main("--force" in sys.argv)

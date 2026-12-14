"""HTML parsing with BeautifulSoup for pages you are allowed to fetch (own site, partner pages, saved HTML).

Strategy order (most to least stable):
  1. schema.org JSON-LD  <script type="application/ld+json"> Product/Offer  – survives redesigns
  2. embedded app state  (e.g. __NEXT_DATA__) – not implemented here, same idea
  3. CSS selectors on product cards – brittle, last resort
"""
import json
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

from ..services.ingest import RawOffer


def _dec(v) -> Decimal | None:
    try:
        return Decimal(str(v).replace("₹", "").replace(",", "").strip())
    except (InvalidOperation, AttributeError):
        return None


def parse_listing_html(html: str, platform: str) -> list[RawOffer]:
    soup = BeautifulSoup(html, "html.parser")
    out: list[RawOffer] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        for node in data if isinstance(data, list) else [data]:
            if node.get("@type") != "Product":
                continue
            offer = node.get("offers") or {}
            offer = offer[0] if isinstance(offer, list) else offer
            price = _dec(offer.get("price"))
            if price is None:
                continue
            out.append(RawOffer(platform=platform, title=node.get("name", ""), price=price,
                                in_stock="InStock" in str(offer.get("availability", "InStock")),
                                image_url=(node.get("image") or [""])[0] if isinstance(node.get("image"), list)
                                else node.get("image", ""), url=offer.get("url", ""), brand=(node.get("brand") or {}).get("name", "")
                                if isinstance(node.get("brand"), dict) else node.get("brand", "")))
    if out:
        return out
    for card in soup.select("[data-product]"):          # fallback: card markup
        price_el, title = card.select_one("[data-price]"), card.select_one(".title")
        price = _dec(price_el["data-price"]) if price_el else None
        if not title or price is None:
            continue
        mrp_el, img = card.select_one(".mrp"), card.select_one("img")
        eta = card.get("data-eta", "")
        out.append(RawOffer(platform=platform, title=title.get_text(strip=True), price=price,
                            mrp=_dec(mrp_el.get_text()) if mrp_el else None,
                            in_stock="out-of-stock" not in card.get("class", []),
                            delivery_minutes=int(eta) if eta.isdigit() else None,
                            image_url=img.get("src", "") if img else "", category=card.get("data-category", "")))
    return out

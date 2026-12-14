"""Cross-platform product matching.

Every platform words the same product differently ("Amul Milk 500ml", "AMUL  Toned Milk (500 ml)").
We reduce a raw title to a (brand, core-tokens, normalised size) signature:

  1. Size is parsed and converted to base units (kg->g, l->ml, "2 x 500 ml" -> 1000 ml).
  2. Brand = longest known brand prefix, else first word.
  3. Core tokens = remaining words, lower-cased, noise words dropped.
  4. Exact signature -> same item. Otherwise, same brand + same size + fuzzy token overlap.

Heuristic, intentionally explainable. In production add barcode/EAN matching first and queue
low-confidence matches for human review (see docs/DATA_EXTRACTION.md).
"""
import re
from dataclasses import dataclass
from decimal import Decimal
from difflib import SequenceMatcher

KNOWN_BRANDS = ["amul", "tata salt", "tata", "aashirvaad", "fortune", "maggi", "nestle", "britannia", "parle",
                "mother dairy", "saffola", "india gate", "daawat", "red label", "taj mahal", "surf excel",
                "colgate", "dettol", "kellogg's", "kellogs", "haldiram's", "haldirams", "cadbury", "coca-cola",
                "coca cola", "pepsi", "lays", "kurkure", "dabur", "patanjali"]
NOISE = {"pack", "of", "fresh", "new", "combo", "and", "the", "with", "pouch", "packet", "pc", "pcs"}
_QTY = re.compile(r"(?:(\d+)\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kg|kgs|g|gm|gms|gram|grams|l|ltr|litre|litres|liter|ml|pcs|pc|piece|pieces)\b",
                  re.I)
_UNIT = {"kg": ("g", 1000), "kgs": ("g", 1000), "g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1),
         "gram": ("g", 1), "grams": ("g", 1), "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000),
         "litres": ("ml", 1000), "liter": ("ml", 1000), "ml": ("ml", 1), "pcs": ("pc", 1), "pc": ("pc", 1),
         "piece": ("pc", 1), "pieces": ("pc", 1)}


@dataclass(frozen=True)
class Signature:
    brand: str
    tokens: tuple[str, ...]
    size_value: Decimal | None
    size_unit: str

    @property
    def key(self) -> str:
        size = f"{self.size_value.normalize():f}{self.size_unit}" if self.size_value is not None else ""
        return f"{self.brand}|{' '.join(self.tokens)}|{size}"


def parse_quantity(text: str) -> tuple[Decimal | None, str, str]:
    """Return (value in base unit, base unit, text with the quantity removed)."""
    m = _QTY.search(text)
    if not m:
        return None, "", text
    multiplier = int(m.group(1) or 1)
    unit, factor = _UNIT[m.group(3).lower()]
    value = Decimal(m.group(2)) * factor * multiplier
    return value, unit, (text[:m.start()] + " " + text[m.end():])


def signature(title: str, brand_hint: str = "") -> Signature:
    size, unit, rest = parse_quantity(title)
    rest = re.sub(r"[^\w\s']", " ", rest.lower())
    rest = re.sub(r"\s+", " ", rest).strip()
    brand = (brand_hint or "").lower().strip()
    if not brand:
        for b in sorted(KNOWN_BRANDS, key=len, reverse=True):
            if rest.startswith(b + " ") or rest == b:
                brand = b
                break
    if brand and rest.startswith(brand):
        rest = rest[len(brand):]
    elif not brand and rest:
        brand = rest.split()[0]
        rest = rest[len(brand):]
    tokens = tuple(sorted(t for t in rest.split() if t not in NOISE))
    return Signature(brand=brand, tokens=tokens, size_value=size, size_unit=unit)


def similarity(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    if a == b:
        return 1.0
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.9  # one side is just "brand + size": e.g. "Maggi 70g" vs "Maggi Noodles 70g"
    jaccard = len(sa & sb) / len(sa | sb)
    subset = 0.85 if (sa <= sb or sb <= sa) else 0.0     # "atta" ⊂ "whole wheat atta"
    ratio = SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
    return max(jaccard, subset, ratio)


def best_candidate(sig: Signature, candidates: list[tuple[int, Signature]], threshold: float = 0.8):
    """candidates: (catalog_item_id, signature) already filtered to same brand+size. -> (id, score) | None"""
    best = None
    for cid, other in candidates:
        score = similarity(sig.tokens, other.tokens)
        if score >= threshold and (best is None or score > best[1]):
            best = (cid, score)
    return best


def display_name(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip()

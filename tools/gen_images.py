"""Generates original SVG product illustrations into frontend/img/.

Self-contained (no network, no trademarked artwork): each image is a stylised pack/bottle/gadget drawn
in code with the brand name as a text label. Replace any file with a licensed photo of the same name
and the app picks it up.   Usage:  python tools/gen_images.py
"""
import html
import re
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "static" / "img"


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def shade(h, f):
    """f<0 darken, f>0 lighten (-1..1)."""
    r = _rgb(h)
    t = 255 if f > 0 else 0
    return "#%02x%02x%02x" % tuple(round(c + (t - c) * abs(f)) for c in r)


def esc(s):
    return html.escape(s, quote=True)


def fit(text, width, cap=40):
    return max(12, min(cap, round(width / (0.6 * max(len(text), 1)))))


def lum(h):
    r, g, b = _rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def label(brand, name, size, x, y, w, h, color, text="#111827"):
    bar = color
    if lum(color) > 0.55:          # light brand colours (yellow) need a darker ink on the white label
        color = shade(color, -.45)
    fs = fit(brand, w - 24, 34)
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#fff" fill-opacity=".96"/>',
             f'<rect x="{x}" y="{y}" width="{w}" height="6" rx="3" fill="{bar}"/>',
             f'<text x="{x + w / 2}" y="{y + h * .46}" text-anchor="middle" font-family="Poppins,Segoe UI,Arial,sans-serif" '
             f'font-weight="800" font-size="{fs}" fill="{color}" letter-spacing="-.5">{esc(brand)}</text>']
    if name:
        parts.append(f'<text x="{x + w / 2}" y="{y + h * .46 + fit(name, w - 24, 20) + 4}" text-anchor="middle" '
                     f'font-family="Segoe UI,Arial,sans-serif" font-weight="600" font-size="{fit(name, w - 24, 20)}" fill="{text}">{esc(name)}</text>')
    if size:
        parts.append(f'<text x="{x + w / 2}" y="{y + h - 12}" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" '
                     f'font-size="14" font-weight="700" fill="#64748b">{esc(size)}</text>')
    return "".join(parts)


def frame(body, accent, extra_defs=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">
<defs>
<radialGradient id="bg" cx="50%" cy="38%" r="75%"><stop offset="0" stop-color="{shade(accent, .86)}"/><stop offset="1" stop-color="#f1f5f9"/></radialGradient>
<linearGradient id="shine" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".35" stop-color="#fff" stop-opacity="0"/><stop offset=".8" stop-color="#000" stop-opacity=".0"/><stop offset="1" stop-color="#000" stop-opacity=".18"/></linearGradient>
<linearGradient id="side" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".18"/><stop offset=".25" stop-color="#000" stop-opacity="0"/><stop offset=".75" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#000" stop-opacity=".2"/></linearGradient>
<filter id="blur" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
<pattern id="crimp" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#000" fill-opacity=".0"/><rect width="3" height="8" fill="#000" fill-opacity=".16"/></pattern>
{extra_defs}</defs>
<rect width="400" height="400" fill="url(#bg)"/>
<circle cx="330" cy="70" r="90" fill="{accent}" fill-opacity=".07"/><circle cx="60" cy="340" r="70" fill="{accent}" fill-opacity=".06"/>
<ellipse cx="200" cy="356" rx="115" ry="13" fill="#0f172a" fill-opacity=".28" filter="url(#blur)"/>
{body}
</svg>'''


# ------------------------------------------------------------------ packaging
def pouch(brand, name, size, c, a, icon=""):
    d = "M104 74 Q104 62 116 62 H284 Q296 62 296 74 L308 200 Q314 326 286 338 Q200 352 114 338 Q86 326 92 200 Z"
    return (f'<path d="{d}" fill="{c}"/><path d="{d}" fill="url(#side)"/>'
            f'<rect x="102" y="62" width="196" height="26" fill="{shade(c, -.18)}" clip-path="inset(0 round 12px 12px 0 0)"/>'
            f'<rect x="102" y="62" width="196" height="26" fill="url(#crimp)"/><rect x="104" y="88" width="192" height="3" fill="#000" fill-opacity=".12"/>'
            f'<path d="M92 300 Q200 330 308 300 L306 338 Q200 352 94 338Z" fill="{a}" fill-opacity=".9"/>'
            + icon + label(brand, name, size, 120, 126, 160, 132, c) +
            f'<path d="{d}" fill="url(#shine)"/>')


def bottle(brand, name, size, c, a, pump=False):
    d = "M178 78 H222 V116 Q222 132 252 148 Q282 164 282 196 V318 Q282 342 258 342 H142 Q118 342 118 318 V196 Q118 164 148 148 Q178 132 178 116 Z"
    top = ('<rect x="193" y="30" width="14" height="46" rx="4" fill="#334155"/><path d="M186 22 H262 Q268 22 268 30 V36 H200 V30 Z" fill="#1e293b"/>'
           f'<rect x="172" y="64" width="56" height="20" rx="5" fill="{shade(a, -.1)}"/>') if pump else \
          f'<rect x="170" y="52" width="60" height="28" rx="7" fill="{a}"/><rect x="170" y="52" width="60" height="28" rx="7" fill="url(#side)"/>'
    return (top + f'<path d="{d}" fill="{c}" fill-opacity=".92"/><path d="{d}" fill="url(#side)"/>'
            f'<path d="M134 200 Q134 168 156 156" stroke="#fff" stroke-opacity=".5" stroke-width="7" fill="none" stroke-linecap="round"/>'
            + label(brand, name, size, 128, 206, 144, 112, a if a != c else "#111827") +
            f'<path d="{d}" fill="url(#shine)"/>')


def box(brand, name, size, c, a):
    return (f'<polygon points="112,112 152,90 312,90 272,112" fill="{shade(c, .3)}"/>'
            f'<polygon points="272,112 312,90 312,322 272,342" fill="{shade(c, -.28)}"/>'
            f'<rect x="112" y="112" width="160" height="230" fill="{c}"/><rect x="112" y="112" width="160" height="230" fill="url(#side)"/>'
            f'<rect x="112" y="300" width="160" height="42" fill="{a}" fill-opacity=".95"/>'
            + label(brand, name, size, 124, 140, 136, 138, c) +
            f'<polygon points="112,112 152,90 312,90 312,322 272,342 112,342" fill="url(#shine)"/>')


def tube(brand, name, size, c, a):
    body = "M118 92 H282 L252 304 H148 Z"
    return (f'<path d="{body}" fill="#f8fafc"/><path d="M118 92 H282 L270 178 H130 Z" fill="{c}"/>'
            f'<path d="M130 178 H270 L262 232 H138 Z" fill="{a}" fill-opacity=".9"/><path d="{body}" fill="url(#side)"/>'
            f'<rect x="116" y="66" width="168" height="26" rx="4" fill="{shade(c, -.2)}"/><rect x="116" y="66" width="168" height="26" fill="url(#crimp)"/>'
            f'<rect x="156" y="304" width="88" height="40" rx="10" fill="{shade(a, -.05)}"/>'
            f'<text x="200" y="146" text-anchor="middle" font-family="Poppins,Segoe UI,Arial,sans-serif" font-weight="800" font-size="{fit(brand, 120, 30)}" fill="#fff">{esc(brand)}</text>'
            f'<text x="200" y="212" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="{fit(name, 110, 17)}" fill="#fff">{esc(name)}</text>'
            f'<text x="200" y="262" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="14" fill="#64748b">{esc(size)}</text>'
            f'<path d="{body}" fill="url(#shine)"/>')


WHEAT = ('<g stroke="#fff" stroke-opacity=".8" fill="none" stroke-width="3" stroke-linecap="round" transform="translate(200 108)">'
         '<path d="M0 22 V-14"/><path d="M0 -4 q-12 -4 -12 -16 M0 -4 q12 -4 12 -16 M0 8 q-12 -4 -12 -16 M0 8 q12 -4 12 -16"/></g>')


# ------------------------------------------------------------------ gadgets / lifestyle
def earbuds(c, a):
    bud = lambda x, r: (f'<g transform="translate({x} 120) rotate({r})"><rect x="-22" y="0" width="44" height="86" rx="22" fill="{a}"/>'
                        f'<circle cx="0" cy="22" r="26" fill="{c}"/><circle cx="0" cy="22" r="10" fill="#0f172a" fill-opacity=".5"/>'
                        '<ellipse cx="-8" cy="10" rx="8" ry="5" fill="#fff" fill-opacity=".45"/></g>')
    return (bud(150, -14) + bud(250, 14) +
            f'<rect x="108" y="226" width="184" height="104" rx="38" fill="{c}"/><rect x="108" y="226" width="184" height="104" rx="38" fill="url(#shine)"/>'
            f'<path d="M108 262 H292" stroke="#000" stroke-opacity=".18" stroke-width="3"/><circle cx="200" cy="294" r="7" fill="{a}"/>')


def powerbank(c, a):
    return (f'<rect x="140" y="62" width="120" height="282" rx="26" fill="{c}"/><rect x="140" y="62" width="120" height="282" rx="26" fill="url(#side)"/>'
            f'<rect x="162" y="84" width="76" height="14" rx="7" fill="#0f172a" fill-opacity=".5"/>'
            + "".join(f'<rect x="{166 + i * 18}" y="122" width="12" height="12" rx="3" fill="{a}"/>' for i in range(4)) +
            f'<text x="200" y="210" text-anchor="middle" font-family="Poppins,Segoe UI,Arial,sans-serif" font-weight="800" font-size="26" fill="#fff">10000</text>'
            f'<text x="200" y="236" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="16" fill="#fff" fill-opacity=".8">mAh</text>'
            f'<rect x="170" y="290" width="60" height="22" rx="6" fill="#0f172a" fill-opacity=".55"/><rect x="140" y="62" width="120" height="282" rx="26" fill="url(#shine)"/>')


def watch(c, a):
    return (f'<rect x="164" y="30" width="72" height="150" rx="22" fill="#1e293b"/><rect x="164" y="220" width="72" height="150" rx="22" fill="#1e293b"/>'
            f'<circle cx="200" cy="200" r="86" fill="{c}"/><circle cx="200" cy="200" r="74" fill="#0b1220"/>'
            f'<circle cx="200" cy="200" r="66" fill="none" stroke="{a}" stroke-width="5" stroke-dasharray="190 400" stroke-linecap="round" transform="rotate(-90 200 200)"/>'
            f'<text x="200" y="212" text-anchor="middle" font-family="Poppins,Segoe UI,Arial,sans-serif" font-weight="700" font-size="38" fill="#fff">10:09</text>'
            f'<text x="200" y="240" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="14" fill="{a}">72 bpm</text>'
            f'<rect x="284" y="186" width="10" height="28" rx="4" fill="{shade(c, -.2)}"/><circle cx="200" cy="200" r="86" fill="url(#shine)"/>')


def tshirt(c, a):
    d = "M150 70 Q200 104 250 70 L330 108 L304 166 L276 152 V334 H124 V152 L96 166 L70 108 Z"
    return (f'<path d="{d}" fill="{c}"/><path d="{d}" fill="url(#side)"/><path d="M150 70 Q200 112 250 70" fill="none" stroke="{shade(c, -.25)}" stroke-width="8"/>'
            f'<circle cx="200" cy="210" r="30" fill="{a}" fill-opacity=".9"/><path d="M186 210 l10 10 l20 -22" stroke="#fff" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="url(#shine)"/>')


def mugs(c, a):
    mug = lambda x, y, col: (f'<rect x="{x}" y="{y}" width="92" height="104" rx="14" fill="{col}"/><rect x="{x}" y="{y}" width="92" height="104" rx="14" fill="url(#side)"/>'
                             f'<path d="M{x + 92} {y + 24} h18 a22 22 0 0 1 0 54 h-18" fill="none" stroke="{col}" stroke-width="13"/>'
                             f'<ellipse cx="{x + 46}" cy="{y + 4}" rx="44" ry="9" fill="{shade(col, -.35)}"/><rect x="{x}" y="{y + 66}" width="92" height="14" fill="#fff" fill-opacity=".35"/>')
    return mug(66, 196, c) + mug(214, 196, a) + mug(140, 92, shade(c, .15))


def lamp(c, a):
    return (f'<ellipse cx="200" cy="332" rx="76" ry="14" fill="{c}"/><rect x="190" y="326" width="20" height="8" fill="{shade(c, -.2)}"/>'
            f'<path d="M200 326 L160 200 L238 112" stroke="{c}" stroke-width="12" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="160" cy="200" r="9" fill="{a}"/><path d="M214 84 L286 128 L252 160 L190 118 Z" fill="{c}"/>'
            f'<path d="M190 118 L252 160 L240 178 L170 130Z" fill="{a}" fill-opacity=".95"/><path d="M200 150 L250 200 L190 214 Z" fill="#fde68a" fill-opacity=".35"/>')


def book(title, c, a):
    return (f'<rect x="108" y="64" width="184" height="274" rx="10" fill="{c}"/><rect x="108" y="64" width="22" height="274" rx="8" fill="{shade(c, -.28)}"/>'
            f'<rect x="108" y="64" width="184" height="274" rx="10" fill="url(#side)"/>'
            f'<rect x="146" y="98" width="130" height="86" rx="10" fill="#fff" fill-opacity=".95"/>'
            f'<text x="211" y="132" text-anchor="middle" font-family="Poppins,Segoe UI,Arial,sans-serif" font-weight="800" font-size="26" fill="{c}">Python</text>'
            f'<text x="211" y="160" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="14" fill="#64748b">HANDBOOK</text>'
            f'<circle cx="211" cy="262" r="38" fill="{a}"/><path d="M196 262 h30 M211 247 v30" stroke="#fff" stroke-width="8" stroke-linecap="round"/>'
            f'<rect x="108" y="64" width="184" height="274" rx="10" fill="url(#shine)"/>')


# title -> svg body factory + accent
SPECS = {
    "Amul Milk 500ml": (lambda: pouch("amul", "Taaza Milk", "500 ml", "#1d4ed8", "#fde047"), "#1d4ed8"),
    "Tata Salt 1kg": (lambda: pouch("TATA", "Salt", "1 kg", "#dc2626", "#1d4ed8"), "#dc2626"),
    "Aashirvaad Atta 5kg": (lambda: pouch("aashirvaad", "Whole Wheat Atta", "5 kg", "#ea580c", "#facc15", WHEAT), "#ea580c"),
    "Fortune Oil 1L": (lambda: bottle("Fortune", "Sunflower Oil", "1 L", "#f59e0b", "#b45309"), "#f59e0b"),
    "Maggi 70g": (lambda: pouch("MAGGI", "2-Minute Noodles", "70 g", "#facc15", "#dc2626"), "#facc15"),
    "Amul Butter 100g": (lambda: box("amul", "Butter", "100 g", "#fbbf24", "#dc2626"), "#fbbf24"),
    "Britannia Good Day Cashew 200g": (lambda: box("Good Day", "Cashew Cookies", "200 g", "#b91c1c", "#f59e0b"), "#b91c1c"),
    "Parle-G Biscuits 250g": (lambda: pouch("Parle-G", "Glucose Biscuits", "250 g", "#f59e0b", "#1e3a8a"), "#f59e0b"),
    "Red Label Tea 500g": (lambda: box("Red Label", "Natural Care Tea", "500 g", "#dc2626", "#7f1d1d"), "#dc2626"),
    "Coca-Cola 750ml": (lambda: bottle("Coca-Cola", "", "750 ml", "#4a0e0e", "#dc2626"), "#dc2626"),
    "Saffola Gold Oil 1L": (lambda: bottle("Saffola", "Gold Blended Oil", "1 L", "#ca8a04", "#b91c1c"), "#ca8a04"),
    "India Gate Basmati Rice 1kg": (lambda: pouch("INDIA GATE", "Basmati Rice", "1 kg", "#166534", "#d4a017"), "#166534"),
    "Dettol Handwash 200ml": (lambda: bottle("Dettol", "Hand Wash", "200 ml", "#16a34a", "#166534", pump=True), "#16a34a"),
    "Colgate Strong Teeth 200g": (lambda: tube("Colgate", "Strong Teeth", "200 g", "#dc2626", "#2563eb"), "#dc2626"),
    "Lays Classic Salted 52g": (lambda: pouch("Lay's", "Classic Salted", "52 g", "#eab308", "#2563eb"), "#eab308"),
    # marketplace
    "Wireless Earbuds": (lambda: earbuds("#4f46e5", "#a5b4fc"), "#4f46e5"),
    "Power Bank 10000mAh": (lambda: powerbank("#0f766e", "#5eead4"), "#0f766e"),
    "Smart Watch": (lambda: watch("#475569", "#22d3ee"), "#0891b2"),
    "Cotton T-Shirt": (lambda: tshirt("#0ea5e9", "#f97316"), "#0ea5e9"),
    "Ceramic Mug Set (4)": (lambda: mugs("#f97316", "#14b8a6"), "#f97316"),
    "LED Desk Lamp": (lambda: lamp("#334155", "#f59e0b"), "#f59e0b"),
    "Python Programming Handbook": (lambda: book("Python", "#2563eb", "#facc15"), "#2563eb"),
}


PALETTE = ["#dc2626", "#ea580c", "#ca8a04", "#16a34a", "#0d9488", "#0284c7", "#4f46e5", "#9333ea", "#db2777", "#475569"]
BOTTLE_CATS = {"Cold Drinks & Juices"}
BOX_CATS = {"Tea, Coffee & Health Drinks", "Bakery & Biscuits", "Sweet Tooth", "Breakfast & Instant Food"}


def generic(title, category):
    """Fallback illustration for catalogue items without a real photo."""
    import hashlib
    words = title.split()
    size = re.search(r"\d+(?:\.\d+)?\s?(?:kg|g|ml|l)\b", title, re.I)
    size = size.group(0) if size else ""
    brand = words[0]
    name = " ".join(w for w in words[1:] if w != size and not re.fullmatch(r"\d.*", w))[:22]
    c = PALETTE[int(hashlib.md5(brand.encode()).hexdigest()[:4], 16) % len(PALETTE)]
    a = shade(c, -.3)
    maker = bottle if category in BOTTLE_CATS else box if category in BOX_CATS else pouch
    return (lambda: maker(brand, name, size, c, a)), c


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    has_photo = lambda title: (OUT / f"{slugify(title)}.jpg").exists()
    for title, (make, accent) in SPECS.items():
        if has_photo(title):
            continue
        (OUT / f"{slugify(title)}.svg").write_text(frame(make(), accent), encoding="utf-8")
    # catalogue items not hand-drawn above (SVG is only used when no real photo exists – see scrapers/mock.py)
    import sys
    sys.path.insert(0, str(OUT.parents[1] / "backend"))
    from app.scrapers.catalog_data import CATALOG
    for title, category, _mrp, _q in CATALOG:
        if title not in SPECS and not has_photo(title):
            make, accent = generic(title, category)
            (OUT / f"{slugify(title)}.svg").write_text(frame(make(), accent), encoding="utf-8")
    (OUT / "placeholder.svg").write_text(frame('<rect x="140" y="120" width="120" height="120" rx="20" fill="#cbd5e1"/>', "#94a3b8"), encoding="utf-8")
    print(f"wrote illustrations to {OUT}")


if __name__ == "__main__":
    main()

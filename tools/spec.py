"""Design tokens: colours (HEX for screen, CMYK for print), sizes and type scale.

Everything downstream (PDF / SVG / PNG previews / preflight) reads its numbers
from here, so a single edit re-renders every deliverable consistently.
"""

from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")

INK_LIMIT = 3.0  # 300 % total area coverage, the usual sheet-fed / UV limit

# The one merge field in the artwork.  content/copy.json keeps the token inside
# the copy (「约 {{member_count}} 家会员企业」); the build only substitutes it when
# an explicit value is supplied, so a default build always shows the field itself.
MEMBER_COUNT_TOKEN = "{{member_count}}"

# Set by tools/build.py --member-count, read by model.build_all().  None keeps the
# merge field visible, an int (or "N") is substituted at build time.
MEMBER_COUNT_OVERRIDE = None


def set_member_count(value) -> None:
    global MEMBER_COUNT_OVERRIDE
    MEMBER_COUNT_OVERRIDE = value


def parse_member_count(raw):
    """None -> keep the merge field; "N" -> literal N; digits -> that number."""
    if raw is None:
        return None
    value = str(raw).strip()
    if value.upper() == "N":
        return "N"
    if value.isdigit() and int(value) > 0:
        return str(int(value))
    raise SystemExit(
        "invalid --member-count %r: pass a positive integer (e.g. 120) or N" % raw)


def render_member_count(template: str, value=None) -> str:
    """Substitute the merge field; without a value the token stays in place."""
    if value is None:
        return template
    return template.replace(MEMBER_COUNT_TOKEN, str(value))


def _load(name: str) -> dict:
    with open(os.path.join(CONTENT, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


class Color:
    """A named CMYK ink build plus the HEX value it is derived from."""

    __slots__ = ("name", "cmyk", "hex", "role")

    def __init__(self, name: str, cmyk, hex_value: str, role: str = ""):
        self.name = name
        self.cmyk = tuple(float(round(v, 4)) for v in cmyk)
        self.hex = hex_value
        self.role = role

    @property
    def ink_total(self) -> float:
        return sum(self.cmyk)

    def blended(self, other: "Color", amount: float, name: str = "") -> "Color":
        """Linear mix in ink space: amount=0 -> self, amount=1 -> other."""
        mix = tuple(round(a * (1 - amount) + b * amount, 4) for a, b in zip(self.cmyk, other.cmyk))
        return Color(name or (self.name + "+" + other.name), mix, self.hex, "derived")

    def rgb(self):
        """CMYK -> sRGB preview (multiplicative model, no ICC).

        Used for previews, contrast checks and the derived HEX of tint tokens;
        the PDF always receives the ink values in ``cmyk`` untouched.
        """
        c, m, y, k = self.cmyk
        r = 255 * (1 - c) * (1 - k)
        g = 255 * (1 - m) * (1 - k)
        b = 255 * (1 - y) * (1 - k)
        return (int(round(r)), int(round(g)), int(round(b)))

    def hex_from_cmyk(self) -> str:
        return "#%02X%02X%02X" % self.rgb()

    def hex_rgb(self) -> tuple:
        h = self.hex.lstrip("#")
        return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))

    def __repr__(self) -> str:
        return "Color(%s %s)" % (self.name, self.cmyk)


class Brand:
    def __init__(self, raw: dict):
        self.raw = raw
        self.brand_name = raw["brand_name"]
        self.ink_limit = float(raw.get("ink_limit", INK_LIMIT))
        self.colors = {}
        for key, spec in raw["colors"].items():
            color = Color(key, spec["cmyk"], spec.get("hex", ""), spec.get("role", ""))
            if not color.hex:
                # tint tokens only carry an ink build; derive their screen value
                color.hex = color.hex_from_cmyk()
            self.colors[key] = color
        self.type = raw["type"]
        self.scale = dict(self.type["scale_mm"])
        self.line_height = self.type["line_height"]
        self.min_em = float(self.type["min_em_mm"])

    def color(self, name: str) -> Color:
        try:
            return self.colors[name]
        except KeyError as exc:
            raise SystemExit("unknown colour token %r (known: %s)" % (name, ", ".join(sorted(self.colors)))) from exc

    def size(self, key: str) -> float:
        try:
            return float(self.scale[key])
        except KeyError as exc:
            raise SystemExit("unknown type size %r" % (key,)) from exc


class Size:
    def __init__(self, raw: dict, geo: dict):
        self.id = raw["id"]
        self.width = float(raw["width_mm"])
        self.height = float(raw["height_mm"])
        self.role = raw.get("role", "")
        self.bleed = float(geo["bleed_mm"])
        self.stand_zone = float(geo["stand_zone_mm"])
        self.bottom_zone = float(geo["bottom_zone_mm"])
        self.hero_ratio = float(geo["hero_ratio"])
        self.margin_ratio = float(geo["margin_ratio"])

    # --- derived geometry -------------------------------------------------
    @property
    def page_width(self) -> float:
        """Page width including bleed on both sides."""
        return self.width + 2 * self.bleed

    @property
    def page_height(self) -> float:
        return self.height + 2 * self.bleed

    @property
    def margin(self) -> float:
        return round(self.width * self.margin_ratio, 2)

    @property
    def content_width(self) -> float:
        return round(self.width - 2 * self.margin, 2)

    @property
    def hero_height(self) -> float:
        return round(self.height * self.hero_ratio, 2)

    @property
    def hero_bottom(self) -> float:
        """Y (from trim bottom) where the hero band ends."""
        return round(self.height - self.hero_height, 2)

    @property
    def stand_floor(self) -> float:
        """Highest Y that content may reach (top band is reserved)."""
        return round(self.height - self.stand_zone, 2)

    @property
    def bottom_ceiling(self) -> float:
        """Lowest Y that content may reach (bottom band stays clear)."""
        return self.bottom_zone

    def __repr__(self) -> str:
        return "Size(%s %.0fx%.0f mm)" % (self.id, self.width, self.height)


def load():
    brand = Brand(_load("brand.json"))
    geo = _load("sizes.json")
    sizes = [Size(raw, geo) for raw in geo["sizes"]]
    copy = _load("copy.json")
    return brand, sizes, copy, geo

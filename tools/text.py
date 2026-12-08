"""Type handling: font registration, measurement, wrapping and ink metrics.

The same three TTF faces are registered with ReportLab and used by the PNG
renderer, so a measurement is identical in PDF, SVG and preview output.
"""

from __future__ import annotations

import os

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont as FTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")

FACES = {
    "regular": ("NotoSansSC-Regular.ttf", "NotoSansSC"),
    "medium": ("NotoSansSC-Medium.ttf", "NotoSansSC-Medium"),
    "bold": ("NotoSansSC-Bold.ttf", "NotoSansSC-Bold"),
}

# Reference glyphs for the "字高" (character height) metric.  They are the
# densest common hanzi shapes, so the measured value is a floor, not a best case.
INK_REFERENCE_GLYPHS = "国会员平台权益加空让"

_registered = False
_metrics = {}


def font_path(weight: str) -> str:
    return os.path.join(FONT_DIR, FACES[weight][0])


def font_name(weight: str) -> str:
    return FACES[weight][1]


def register() -> None:
    global _registered
    if _registered:
        return
    for weight, (filename, name) in FACES.items():
        path = os.path.join(FONT_DIR, filename)
        if not os.path.isfile(path):
            raise SystemExit(
                "missing font %s - run: python tools/fonts.py" % os.path.relpath(path, ROOT)
            )
        pdfmetrics.registerFont(TTFont(name, path))
    _registered = True


def width_mm(text: str, weight: str, size_mm: float, char_space_mm: float = 0.0) -> float:
    """Advance width of *text* at *size_mm* em, in millimetres."""
    register()
    pt = size_mm * (72.0 / 25.4)
    w = pdfmetrics.stringWidth(text, font_name(weight), pt)
    w += char_space_mm * (72.0 / 25.4) * max(0, len(text) - 1)
    return w * (25.4 / 72.0)


def ink_ratio(weight: str = "regular") -> float:
    """Fraction of the em square covered vertically by the reference hanzi."""
    if weight in _metrics:
        return _metrics[weight]
    font = FTFont(font_path(weight))
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    glyphs = font.getGlyphSet()
    worst = 1.0
    for ch in INK_REFERENCE_GLYPHS:
        gname = cmap.get(ord(ch))
        if not gname:
            raise SystemExit(
                "font subset lacks reference glyph %r - run: python tools/fonts.py --force" % ch
            )
        pen = BoundsPen(glyphs)
        glyphs[gname].draw(pen)
        if pen.bounds is None:
            continue
        ymin, ymax = pen.bounds[1], pen.bounds[3]
        worst = min(worst, (ymax - ymin) / upm)
    _metrics[weight] = worst
    return worst


def ink_height_mm(size_mm: float, weight: str = "regular") -> float:
    """Measured hanzi ink height (mm) for a given em size."""
    return round(size_mm * ink_ratio(weight), 2)


# Characters that must not begin / end a line (simple CJK kinsoku set).
NO_LINE_START = "，。、；：！？）》」』】%‰°·…—～"
NO_LINE_END = "（《「『【"


def wrap(text: str, weight: str, size_mm: float, max_width_mm: float,
         char_space_mm: float = 0.0, max_lines: int | None = None) -> list:
    """Greedy CJK-aware line breaking, returns a list of line strings."""
    if not text:
        return [""]
    lines = []
    current = ""
    for ch in text:
        trial = current + ch
        if width_mm(trial, weight, size_mm, char_space_mm) <= max_width_mm or not current:
            current = trial
            continue
        # Overflow: look for a break point that respects kinsoku.
        if ch in NO_LINE_START and len(current) > 1:
            # keep the punctuation with the previous character
            current += ch
            lines.append(current)
            current = ""
            continue
        if current[-1] in NO_LINE_END and len(current) > 1:
            lines.append(current[:-1])
            current = current[-1] + ch
            continue
        lines.append(current)
        current = ch
    if current:
        lines.append(current)
    if max_lines is not None and len(lines) > max_lines:
        raise ValueError("text %r needs %d lines, budget is %d" % (text, len(lines), max_lines))
    return lines

"""SVG renderer: the editable source layer of the delivery.

The SVG opens in Illustrator / Inkscape / Figma with live text (no outlines), one
group per layer, and data-* attributes on every node that carries copy, so a
client can swap the placeholder brand, the member count or the event block
without redrawing anything.

Screen colours are used here (the CMYK build lives only in the PDF); the tonal
field is the sRGB twin of the print raster, at the same size and dpi.
"""

from __future__ import annotations

import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import model  # noqa: E402
import spec  # noqa: E402
import text as T  # noqa: E402
from scene import Arc, Circle, ImageEl, Line, Polyline, QrEl, Rect, Text  # noqa: E402

OUT_DIR = os.path.join(ROOT, "out", "svg")
FONT_REL = "../../assets/fonts"
WEIGHT_FILES = {
    "regular": "NotoSansSC-Regular.ttf",
    "medium": "NotoSansSC-Medium.ttf",
    "bold": "NotoSansSC-Bold.ttf",
}


def _n(value: float) -> str:
    return ("%.3f" % value).rstrip("0").rstrip(".")


class SvgWriter:
    def __init__(self, doc):
        self.doc = doc
        self.size = doc.size
        self.ph = doc.size.page_height
        self.b = doc.size.bleed
        self.parts = []
        self.groups = {}

    # -- helpers -----------------------------------------------------------
    def y(self, value: float) -> float:
        """Trim-space baseline -> SVG coordinate (origin top-left)."""
        return self.ph - (value + self.b)

    def add(self, group: str, markup: str):
        self.groups.setdefault(group, []).append(markup)

    @staticmethod
    def _fill(el) -> str:
        color = getattr(el, "fill", None)
        return color.hex if color is not None else "none"

    @staticmethod
    def _stroke(el) -> str:
        color = getattr(el, "stroke", None)
        return color.hex if color is not None else "none"

    # -- elements ----------------------------------------------------------
    def rect(self, el: Rect, group: str):
        attrs = 'x="%s" y="%s" width="%s" height="%s"' % (
            _n(el.x + self.b), _n(self.y(el.y + el.h)), _n(el.w), _n(el.h))
        if el.radius:
            attrs += ' rx="%s" ry="%s"' % (_n(el.radius), _n(el.radius))
        attrs += ' fill="%s"' % self._fill(el)
        if el.stroke is not None:
            attrs += ' stroke="%s" stroke-width="%s"' % (el.stroke.hex, _n(el.lw))
        self.add(group, "    <rect %s/>" % attrs)

    def circle(self, el: Circle, group: str):
        attrs = 'cx="%s" cy="%s" r="%s"' % (
            _n(el.cx + self.b), _n(self.y(el.cy)), _n(el.r))
        attrs += ' fill="%s"' % self._fill(el)
        if el.stroke is not None:
            attrs += ' stroke="%s" stroke-width="%s"' % (el.stroke.hex, _n(el.lw))
        self.add(group, "    <circle %s/>" % attrs)

    def line(self, el: Line, group: str):
        self.add(group, '    <line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>'
                 % (_n(el.x1 + self.b), _n(self.y(el.y1)), _n(el.x2 + self.b),
                    _n(self.y(el.y2)), el.color.hex, _n(el.lw)))

    def poly(self, el, group: str):
        pts = " ".join("%s,%s" % (_n(x + self.b), _n(self.y(y))) for x, y in el.points)
        closed = getattr(el, "closed", False)
        tag = "polygon" if closed else "polyline"
        attrs = 'points="%s" fill="%s"' % (pts, self._fill(el))
        if getattr(el, "stroke", None) is not None:
            attrs += ' stroke="%s" stroke-width="%s"' % (el.stroke.hex, _n(el.lw))
        self.add(group, "    <%s %s/>" % (tag, attrs))

    def image(self, el: ImageEl, group: str):
        if el.role != "art-preview":
            return
        rel = os.path.relpath(os.path.join(ROOT, el.path), OUT_DIR).replace("\\", "/")
        self.add(group, '    <image x="%s" y="%s" width="%s" height="%s" preserveAspectRatio="none" href="%s"/>'
                 % (_n(el.x + self.b), _n(self.y(el.y + el.h)), _n(el.w), _n(el.h), rel))

    def qr(self, el: QrEl, group: str):
        m = el.module_mm()
        n = el.MODULES
        d = []
        for col, row, dark in el.cells():
            if not dark:
                continue
            x = el.x + (col + el.quiet) * m + self.b
            y = self.y(el.y + (n - row + el.quiet) * m)
            d.append("M%s %sh%sv%sh-%sz" % (_n(x), _n(y), _n(m), _n(m), _n(m)))
        self.add(group, '    <path d="%s" fill="%s"/>' % ("".join(d), el.fg.hex))

    def text(self, el: Text, group: str):
        anchor = {"left": "start", "right": "end", "center": "middle"}[el.align]
        attrs = ('x="%s" y="%s" font-family="Noto Sans SC" font-weight="%s" font-size="%s" '
                 'fill="%s" text-anchor="%s"' % (
                     _n(el.anchor_x() + self.b), _n(self.y(el.y)), el.weight,
                     _n(el.size), el.color.hex, anchor))
        if el.char_space:
            attrs += ' letter-spacing="%s"' % _n(el.char_space)
        if el.token:
            attrs += ' data-token="%s"' % escape(el.token)
        attrs += ' data-role="%s"' % escape(el.role)
        self.add(group, '    <text %s>%s</text>' % (attrs, escape(el.content)))

    # -- document ----------------------------------------------------------
    def write(self, path: str) -> str:
        size = self.size
        head = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"',
            '     width="%smm" height="%smm" viewBox="0 0 %s %s" version="1.1">'
            % (_n(size.page_width), _n(size.page_height), _n(size.page_width), _n(size.page_height)),
            "  <title>%s</title>" % escape(self.doc.title + " " + size.id),
            "  <desc>%s</desc>" % escape(
                "Editable source. Trim %.0f x %.0f mm, bleed %.0f mm, stand band %.0f mm, "
                "keep-clear band %.0f mm." % (size.width, size.height, size.bleed,
                                               size.stand_zone, size.bottom_zone)),
            "  <defs>",
        ]
        for weight, filename in WEIGHT_FILES.items():
            head.append('    <style type="text/css"><![CDATA[@font-face { font-family: "Noto Sans SC"; '
                        'font-weight: %s; src: url("%s/%s") format("truetype"); }]]></style>'
                        % ({"regular": 400, "medium": 500, "bold": 700}[weight], FONT_REL, filename))
        head.append("  </defs>")
        order = ["field", "art", "panels", "icons", "copy"]
        body = []
        for group in order:
            if group not in self.groups:
                continue
            body.append('  <g id="%s" inkscape:groupmode="layer" inkscape:label="%s">' % (group, group)
                        if False else '  <g id="%s">' % group)
            body.extend(self.groups[group])
            body.append("  </g>")
        # bleed guides: trim rectangle as a non-printing guide layer
        body.append('  <g id="guides" fill="none" stroke="#E4572E" stroke-width="0.6" '
                    'stroke-dasharray="6 4" opacity="0.9">')
        body.append('    <rect x="%s" y="%s" width="%s" height="%s"/>'
                    % (_n(size.bleed), _n(size.bleed), _n(size.width), _n(size.height)))
        body.append('    <rect x="0" y="0" width="%s" height="%s"/>'
                    % (_n(size.page_width), _n(size.page_height)))
        body.append("  </g>")
        body.append('  <g id="zone-guides" fill="none" stroke="#7A8AA8" stroke-width="0.6" '
                    'stroke-dasharray="3 3">')
        body.append('    <line x1="0" y1="%s" x2="%s" y2="%s"/>'
                    % (_n(size.bleed + size.stand_zone),
                       _n(size.page_width), _n(size.bleed + size.stand_zone)))
        body.append('    <line x1="0" y1="%s" x2="%s" y2="%s"/>'
                    % (_n(self.y(size.hero_bottom)), _n(size.page_width), _n(self.y(size.hero_bottom))))
        body.append("  </g>")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(head + body + ["</svg>", ""]))
        return path

    def group_for(self, el) -> str:
        if isinstance(el, ImageEl):
            return "field"
        if el.role in ("background", "art", "art-preview", "rule"):
            return "art"
        if el.role in ("panel", "qr"):
            return "panels"
        if el.role in ("icon",):
            return "icons"
        return "copy"


def render(doc, out_path: str) -> str:
    writer = SvgWriter(doc)
    for el in doc.elements:
        group = writer.group_for(el)
        if isinstance(el, Rect):
            writer.rect(el, group)
        elif isinstance(el, Circle):
            writer.circle(el, group)
        elif isinstance(el, Line):
            writer.line(el, group)
        elif isinstance(el, (Polyline, Arc)):
            writer.poly(el, group)
        elif isinstance(el, QrEl):
            writer.qr(el, group)
        elif isinstance(el, ImageEl):
            writer.image(el, group)
        elif isinstance(el, Text):
            writer.text(el, group)
        else:
            raise SystemExit("cannot render %r" % (el,))
    return writer.write(out_path)


def out_path_for(doc) -> str:
    return os.path.join(OUT_DIR, "%s__%s.svg" % (doc.id, doc.size.id))


def main(argv=None) -> int:
    brand, sizes, copy, _ = spec.load()
    T.register()
    os.makedirs(OUT_DIR, exist_ok=True)
    docs = model.build_all(brand, sizes, copy)
    for doc in docs:
        path = render(doc, out_path_for(doc))
        print("wrote %s (%.1f KB)" % (os.path.relpath(path, ROOT).replace("\\", "/"),
                                      os.path.getsize(path) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())

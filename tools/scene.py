"""Scene graph shared by the PDF, SVG and PNG renderers.

Coordinates are millimetres in *trim space*: the origin is the bottom-left
corner of the trim box, X grows right, Y grows up.  The page adds the bleed
offset, so every renderer applies  y_page = y + bleed.
"""

from __future__ import annotations

import math

import text as T


class Element:
    kind = "element"
    role = "misc"

    def bbox(self):
        raise NotImplementedError

    def describe(self) -> dict:
        return {"kind": self.kind, "role": self.role, "bbox": [round(v, 2) for v in self.bbox()]}


class Rect(Element):
    kind = "rect"

    def __init__(self, x, y, w, h, fill=None, stroke=None, lw=0.0, radius=0.0, role="panel"):
        self.x, self.y, self.w, self.h = float(x), float(y), float(w), float(h)
        self.fill, self.stroke, self.lw, self.radius = fill, stroke, float(lw), float(radius)
        self.role = role

    def bbox(self):
        grow = self.lw / 2 if self.stroke else 0
        return (self.x - grow, self.y - grow, self.x + self.w + grow, self.y + self.h + grow)


class Circle(Element):
    kind = "circle"

    def __init__(self, cx, cy, r, fill=None, stroke=None, lw=0.0, role="icon"):
        self.cx, self.cy, self.r = float(cx), float(cy), float(r)
        self.fill, self.stroke, self.lw = fill, stroke, float(lw)
        self.role = role

    def bbox(self):
        grow = self.lw / 2 if self.stroke else 0
        return (self.cx - self.r - grow, self.cy - self.r - grow,
                self.cx + self.r + grow, self.cy + self.r + grow)


class Line(Element):
    kind = "line"

    def __init__(self, x1, y1, x2, y2, color, lw=0.5, dash=None, role="rule"):
        self.x1, self.y1, self.x2, self.y2 = float(x1), float(y1), float(x2), float(y2)
        self.color, self.lw, self.dash = color, float(lw), dash
        self.role = role

    def bbox(self):
        g = self.lw / 2
        return (min(self.x1, self.x2) - g, min(self.y1, self.y2) - g,
                max(self.x1, self.x2) + g, max(self.y1, self.y2) + g)


class Polyline(Element):
    kind = "polyline"

    def __init__(self, points, closed=False, fill=None, stroke=None, lw=0.0, role="icon"):
        self.points = [(float(x), float(y)) for x, y in points]
        self.closed, self.fill, self.stroke, self.lw = bool(closed), fill, stroke, float(lw)
        self.role = role

    def bbox(self):
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        g = self.lw / 2
        return (min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g)


class Arc(Element):
    """Circular arc drawn as a polyline (start/end in degrees, 0 = +X axis)."""

    kind = "arc"

    def __init__(self, cx, cy, r, start_deg, end_deg, color, lw, role="art"):
        self.cx, self.cy, self.r = float(cx), float(cy), float(r)
        self.start, self.end = float(start_deg), float(end_deg)
        self.color, self.lw, self.role = color, float(lw), role
        steps = max(8, int(abs(self.end - self.start) / 3))
        self.points = [
            (self.cx + self.r * math.cos(math.radians(self.start + (self.end - self.start) * i / steps)),
             self.cy + self.r * math.sin(math.radians(self.start + (self.end - self.start) * i / steps)))
            for i in range(steps + 1)
        ]

    def bbox(self):
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        g = self.lw / 2
        return (min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g)


class Text(Element):
    kind = "text"

    def __init__(self, x, y, content, size, weight="regular", color=None, align="left",
                 char_space=0.0, role="text", token=None, line_of=None):
        self.x, self.y = float(x), float(y)
        self.content = content
        self.size = float(size)
        self.weight = weight
        self.color = color
        self.align = align
        self.char_space = float(char_space)
        self.role = role
        self.token = token          # name of the replaceable variable, if any
        self.line_of = line_of      # index of the line within the source paragraph
        if weight not in ("regular", "medium", "bold"):
            raise SystemExit("unknown weight %r" % (weight,))
        if self.size < 1:
            raise SystemExit("text %r has a zero size" % content)

    @property
    def width(self) -> float:
        return T.width_mm(self.content, self.weight, self.size, self.char_space)

    @property
    def ink_top(self) -> float:
        return self.y + T.ink_ratio(self.weight) * self.size * 0.99

    @property
    def ink_bottom(self) -> float:
        return self.y - self.size * 0.15

    def anchor_x(self) -> float:
        if self.align == "left":
            return self.x
        if self.align == "right":
            return self.x - self.width
        return self.x - self.width / 2

    def bbox(self):
        x0 = self.anchor_x()
        return (x0, self.ink_bottom, x0 + self.width, self.ink_top)

    def describe(self):
        d = super().describe()
        d.update({
            "text": self.content, "size": round(self.size, 2), "weight": self.weight,
            "color": self.color.name if self.color else None,
            "ink_height_mm": T.ink_height_mm(self.size, self.weight),
            "token": self.token,
        })
        return d


class ImageEl(Element):
    kind = "image"

    def __init__(self, path, x, y, w, h, dpi, role="art", note=""):
        self.path, self.x, self.y, self.w, self.h = path, float(x), float(y), float(w), float(h)
        self.dpi, self.role, self.note = float(dpi), role, note

    def bbox(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)

    def describe(self):
        d = super().describe()
        d.update({"path": self.path, "dpi": self.dpi,
                  "size_mm": [round(self.w, 2), round(self.h, 2)]})
        return d


class QrEl(Element):
    """Vector QR placeholder: 25x25 modules, three finder patterns, deterministic data."""

    kind = "qr"
    MODULES = 25

    def __init__(self, x, y, size, fg, bg, quiet_modules=1, seed=2729, role="qr"):
        self.x, self.y, self.size = float(x), float(y), float(size)
        self.fg, self.bg = fg, bg
        self.quiet = quiet_modules
        self.seed = seed
        self.role = role

    def bbox(self):
        return (self.x, self.y, self.x + self.size, self.y + self.size)

    def module_mm(self) -> float:
        return self.size / (self.MODULES + 2 * self.quiet)

    def cells(self):
        """Yield (col, row, is_dark) for the data area, finder patterns included."""
        n = self.MODULES
        finders = [(0, 0), (n - 7, 0), (0, n - 7)]
        out = []
        for row in range(n):
            for col in range(n):
                dark = False
                for fx, fy in finders:
                    if fx <= col < fx + 7 and fy <= row < fy + 7:
                        ring = col in (fx, fx + 6) or row in (fy, fy + 6)
                        core = 2 <= col - fx <= 4 and 2 <= row - fy <= 4
                        dark = ring or core
                        break
                else:
                    if (col in (6,) or row in (6,)) and not (col < 8 or row < 8):
                        dark = (col + row) % 2 == 0      # timing pattern
                    else:
                        h = (col * 73856093) ^ (row * 19349663) ^ (self.seed * 83492791)
                        dark = (h >> 5) % 3 == 0
                out.append((col, row, dark))
        return out


class Document:
    def __init__(self, doc_id, variant, size, title, subtitle="", tag=None):
        self.id = doc_id
        self.variant = variant
        self.size = size
        self.title = title
        self.subtitle = subtitle
        self.tag = tag
        self.elements = []
        self.notes = []

    # -- adding ------------------------------------------------------------
    def add(self, element):
        self.elements.append(element)
        return element

    def text(self, x, y, content, size, weight="regular", color=None, align="left",
             char_space=0.0, role="text", token=None, line_of=None):
        return self.add(Text(x, y, content, size, weight, color, align, char_space, role, token, line_of))

    def paragraph(self, x, y, lines, size, weight="regular", color=None, align="left",
                  line_height=1.4, char_space=0.0, role="text", token=None):
        """Stack *lines* downward from baseline *y*; returns the last baseline."""
        cursor = y
        for i, line in enumerate(lines):
            self.text(x, cursor, line, size, weight, color, align, char_space, role, token, line_of=i)
            cursor -= size * line_height
        return cursor + size * line_height

    # -- queries -----------------------------------------------------------
    def texts(self):
        return [e for e in self.elements if isinstance(e, Text)]

    def images(self):
        return [e for e in self.elements if isinstance(e, ImageEl)]

    def content_elements(self):
        """Everything that carries information (used for the keep-clear bands)."""
        return [e for e in self.elements if e.role not in ("background", "art", "bleed", "decoration")]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "variant": self.variant,
            "size_id": self.size.id,
            "title": self.title,
            "tag": self.tag,
            "geometry": {
                "trim_mm": [self.size.width, self.size.height],
                "bleed_mm": self.size.bleed,
                "page_mm": [round(self.size.page_width, 2), round(self.size.page_height, 2)],
                "margin_mm": self.size.margin,
                "hero_bottom_mm": self.size.hero_bottom,
                "stand_zone_mm": self.size.stand_zone,
                "bottom_zone_mm": self.size.bottom_zone,
            },
            "notes": self.notes,
            "elements": [e.describe() for e in self.elements],
        }

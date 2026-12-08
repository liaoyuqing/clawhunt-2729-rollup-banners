"""Line-art pictograms for the four core services (100 x 100 unit box, Y up)."""

from __future__ import annotations

from scene import Circle, Line, Polyline, Rect

BOX = 100.0


def _map(px, py, x0, y0, size):
    return (x0 + px / BOX * size, y0 + py / BOX * size)


def draw(doc, name, x0, y0, size, color, lw=None):
    """Draw pictogram *name* into the 100x100 box anchored at (x0, y0)."""
    lw = lw if lw is not None else size * 0.055
    if name == "hub":
        # central data node wired to three satellites: the member data hub
        import math
        cx, cy = _map(50, 50, x0, y0, size)
        ring = size * 0.36
        nodes = [(90, size * 0.075), (210, size * 0.062), (330, size * 0.062)]
        for ang, r in nodes:
            nx = cx + math.cos(math.radians(ang)) * ring
            ny = cy + math.sin(math.radians(ang)) * ring
            doc.add(Line(cx, cy, nx, ny, color, lw * 0.62, role="icon"))
            doc.add(Circle(nx, ny, r, fill=None, stroke=color, lw=lw * 0.85, role="icon"))
        doc.add(Circle(cx, cy, size * 0.145, fill=color, stroke=None, role="icon"))
    elif name == "link":
        # two nodes joined by a link: resource matching
        ax, ay = _map(26, 50, x0, y0, size)
        bx, by = _map(74, 50, x0, y0, size)
        doc.add(Circle(ax, ay, size * 0.145, fill=None, stroke=color, lw=lw, role="icon"))
        doc.add(Circle(bx, by, size * 0.145, fill=None, stroke=color, lw=lw, role="icon"))
        doc.add(Line(ax + size * 0.145, ay, bx - size * 0.145, by, color, lw * 0.75, role="icon"))
        doc.add(Circle(ax, ay, size * 0.045, fill=color, stroke=None, role="icon"))
        doc.add(Circle(bx, by, size * 0.045, fill=color, stroke=None, role="icon"))
    elif name == "book":
        # open book: two pages meeting at the spine
        left = [(14, 26), (48, 34), (48, 74), (14, 66)]
        right = [(86, 26), (52, 34), (52, 74), (86, 66)]
        for page in (left, right):
            doc.add(Polyline([_map(px, py, x0, y0, size) for px, py in page], closed=True,
                             fill=None, stroke=color, lw=lw * 0.8, role="icon"))
        doc.add(Line(*_map(50, 34, x0, y0, size), *_map(50, 74, x0, y0, size),
                     color, lw * 0.6, role="icon"))
    elif name == "chart":
        # dashboard: three bars over a baseline with a trend stroke
        base_y = 24
        doc.add(Line(*_map(16, base_y, x0, y0, size), *_map(86, base_y, x0, y0, size), color, lw * 0.8, role="icon"))
        for i, (bx, bh) in enumerate(((26, 26), (46, 42), (66, 58))):
            x, y = _map(bx, base_y, x0, y0, size)
            w = size * 0.10
            doc.add(Rect(x, y, w, bh / BOX * size, fill=color if i == 2 else None,
                         stroke=color, lw=lw * 0.7, radius=0.0, role="icon"))
        pts = [_map(28, 58, x0, y0, size), _map(48, 68, x0, y0, size), _map(70, 82, x0, y0, size)]
        doc.add(Polyline(pts, closed=False, fill=None, stroke=color, lw=lw * 0.7, role="icon"))
    else:
        raise SystemExit("unknown icon %r" % (name,))


NAMES = ("hub", "link", "book", "chart")

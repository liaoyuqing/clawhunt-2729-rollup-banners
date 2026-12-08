"""PDF renderer: scene graph -> print PDF (DeviceCMYK, bleed + trim boxes).

Every fill and stroke is emitted as an ink build (k / K operators), never as
device RGB, and ReportLab subsets and embeds the three Noto Sans SC faces with
a /ToUnicode map so the copy stays selectable.

The page is the full bleed size; the trim box is written afterwards with pypdf
so a prepress operator sees bleed 3 mm, trim 800 x 2000 mm and the media box in
the place they expect.
"""

from __future__ import annotations

import os
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.lib.colors import CMYKColor
from reportlab.pdfgen import canvas as rl_canvas

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import model  # noqa: E402
import spec  # noqa: E402
import text as T  # noqa: E402
from scene import (Arc, Circle, Document, ImageEl, Line, Polyline, QrEl,  # noqa: E402
                   Rect, Text)

MM = 72.0 / 25.4
OUT_DIR = os.path.join(ROOT, "out", "pdf")
TITLE_SUFFIX = "print PDF"


def _ink(color):
    return CMYKColor(*color.cmyk)


def _draw_text(c, el: Text):
    c.setFillColor(_ink(el.color))
    c.setFont(T.font_name(el.weight), el.size * MM)
    x = el.anchor_x()
    if el.char_space:
        obj = c.beginText(x * MM, el.y * MM)
        obj.setFont(T.font_name(el.weight), el.size * MM)
        obj.setCharSpace(el.char_space * MM)
        obj.textOut(el.content)
        c.drawText(obj)
    else:
        c.drawString(x * MM, el.y * MM, el.content)


def _draw_circle(c, el: Circle):
    if el.fill is not None:
        c.setFillColor(_ink(el.fill))
        c.circle(el.cx * MM, el.cy * MM, el.r * MM, stroke=0, fill=1)
    if el.stroke is not None:
        c.setStrokeColor(_ink(el.stroke))
        c.setLineWidth(el.lw * MM)
        c.circle(el.cx * MM, el.cy * MM, el.r * MM, stroke=1, fill=0)


def _draw_polyline(c, el):
    closed = getattr(el, "closed", False)
    fill = getattr(el, "fill", None)
    stroke = getattr(el, "stroke", None)
    pts = [(x * MM, y * MM) for x, y in el.points]

    def make_path():
        path = c.beginPath()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        if closed:
            path.close()
        return path

    if fill is not None:
        c.setFillColor(_ink(fill))
        c.drawPath(make_path(), stroke=0, fill=1)
    if stroke is not None:
        c.setStrokeColor(_ink(stroke))
        c.setLineWidth(el.lw * MM)
        c.drawPath(make_path(), stroke=1, fill=0)


def _draw_qr(c, el: QrEl):
    m = el.module_mm()
    n = el.MODULES
    if el.bg is not None:
        c.setFillColor(_ink(el.bg))
        c.rect(el.x * MM, el.y * MM, el.size * MM, el.size * MM, stroke=0, fill=1)
    c.setFillColor(_ink(el.fg))
    for col, row, dark in el.cells():
        if not dark:
            continue
        x = el.x + (col + el.quiet) * m
        y = el.y + (n - 1 - row + el.quiet) * m
        c.rect(x * MM, y * MM, m * MM, m * MM, stroke=0, fill=1)


def render(doc: Document, out_path: str) -> str:
    size = doc.size
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    T.register()   # the page stream starts in the regular subset
    c = rl_canvas.Canvas(
        out_path,
        pagesize=(size.page_width * MM, size.page_height * MM),
        pageCompression=1,
        invariant=1,          # deterministic output: byte-identical rebuilds
        pdfVersion=(1, 6),
        # Never reference the built-in Helvetica: the page stream starts in the
        # regular subset so every font resource in the file is embedded.
        initialFontName=T.font_name("regular"),
        initialFontSize=10,
    )
    c.setTitle("%s (%s %s)" % (doc.title, size.id, doc.tag or doc.subtitle))
    c.setAuthor(doc.notes[0] if doc.notes else "")
    c.setSubject("Roll-up banner 易拉宝 - %s - %s mm" % (size.id, doc.variant))
    c.setCreator("clawhunt-2729-rollup-banners / tools/render_pdf.py")
    c.setKeywords("CMYK, 出血3mm, 易拉宝, %s" % size.id)

    for el in doc.elements:
        if isinstance(el, ImageEl):
            if el.role == "art-preview":       # screen twin, not for print
                continue
            path = el.path if os.path.isabs(el.path) else os.path.join(ROOT, el.path)
            c.drawImage(path, el.x * MM, el.y * MM, el.w * MM, el.h * MM,
                        preserveAspectRatio=False, mask=None)
        elif isinstance(el, Rect):
            if el.fill is not None:
                c.setFillColor(_ink(el.fill))
            if el.stroke is not None:
                c.setStrokeColor(_ink(el.stroke))
                c.setLineWidth(el.lw * MM)
            if el.radius:
                c.roundRect(el.x * MM, el.y * MM, el.w * MM, el.h * MM,
                            el.radius * MM, stroke=1 if el.stroke else 0,
                            fill=1 if el.fill else 0)
            else:
                c.rect(el.x * MM, el.y * MM, el.w * MM, el.h * MM,
                       stroke=1 if el.stroke else 0, fill=1 if el.fill else 0)
        elif isinstance(el, Circle):
            _draw_circle(c, el)
        elif isinstance(el, Line):
            c.setStrokeColor(_ink(el.color))
            c.setLineWidth(el.lw * MM)
            c.line(el.x1 * MM, el.y1 * MM, el.x2 * MM, el.y2 * MM)
        elif isinstance(el, (Polyline, Arc)):
            _draw_polyline(c, el)
        elif isinstance(el, QrEl):
            _draw_qr(c, el)
        elif isinstance(el, Text):
            _draw_text(c, el)
        else:
            raise SystemExit("cannot render %r" % (el,))
    c.showPage()
    c.save()

    _set_boxes(out_path, size)
    return out_path


def _set_boxes(path: str, size) -> None:
    """MediaBox = bleed size, BleedBox = media, TrimBox = trim 800/850 x 2000."""
    reader = PdfReader(path)
    writer = PdfWriter(clone_from=reader)
    page = writer.pages[0]
    media = [0, 0, size.page_width * MM, size.page_height * MM]
    trim = [size.bleed * MM, size.bleed * MM,
            (size.bleed + size.width) * MM, (size.bleed + size.height) * MM]
    page.mediabox = RectangleObject(media)
    page.bleedbox = RectangleObject(media)
    page.cropbox = RectangleObject(media)
    page.trimbox = RectangleObject(trim)
    page.artbox = RectangleObject(trim)
    with open(path, "wb") as fh:
        writer.write(fh)


def out_path_for(doc: Document) -> str:
    return os.path.join(OUT_DIR, "%s__%s.pdf" % (doc.id, doc.size.id))


def main(argv=None) -> int:
    brand, sizes, copy, _ = spec.load()
    T.register()
    docs = model.build_all(brand, sizes, copy)
    for doc in docs:
        path = render(doc, out_path_for(doc))
        print("wrote %s (%.1f KB)" % (os.path.relpath(path, ROOT),
                                      os.path.getsize(path) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())

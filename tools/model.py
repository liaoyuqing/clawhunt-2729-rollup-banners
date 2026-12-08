"""Layout model: builds the three banners in both print sizes.

All numbers are millimetres in trim space (origin bottom-left, Y up).  This is
the single source of truth for geometry: the PDF, SVG and PNG renderers only
draw what is built here, and tools/verify.py re-checks the same numbers against
the produced files.

Design system
-------------
* sand brand bar across the top 100 mm (inside the bracket band, decorative)
* deep navy field; hero band = upper third, tonal raster + vector corner motif
* text column on the left; nothing enters the bottom 200 mm keep-clear band
* one accent per banner: orange rules, step numbers and the single strong word
* the bottom-right QR / CTA block always sits above the keep-clear band
"""

from __future__ import annotations

import math

import icons
import spec
import text as T
from scene import Arc, Circle, Document, ImageEl, Line, Polyline, QrEl, Rect

ART_FADE = 150.0        # mm of tonal fade under the hero band

BUILDERS = {}

# Candidate sizes for the member-scale line: the merge field ({{member_count}}) is
# much wider than a filled number, so the line is fitted instead of hard-coded.
SCALE_STEPS = (76.0, 66.0, 56.0, 48.0, 44.0, 40.0, 38.0)


def _fit_size(content: str, steps, max_width: float, weight: str = "bold") -> float:
    """Largest candidate size at which *content* fits inside *max_width* mm."""
    for step in steps:
        if T.width_mm(content, weight, step) <= max_width:
            return step
    return steps[-1]


def _b(size) -> float:
    return size.bleed


class Ctx:
    """Bundle of the document, brand tokens and computed geometry."""

    def __init__(self, doc, brand, size):
        self.doc, self.brand, self.size = doc, brand, size
        self.m = size.margin
        self.cw = size.content_width
        self.W, self.H = size.width, size.height

    def c(self, name):
        return self.brand.color(name)

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.0, radius=0.0, role="panel"):
        return self.doc.add(Rect(x, y, w, h, fill=fill, stroke=stroke, lw=lw,
                                 radius=radius, role=role))

    def rule(self, x1, y1, x2, y2, color, lw=1.2, role="rule"):
        return self.doc.add(Line(x1, y1, x2, y2, color=color, lw=lw, role=role))

    def text(self, x, y, s, size, weight="regular", color=None, align="left",
             char_space=0.0, role="text", token=None):
        return self.doc.text(x, y, s, size, weight, color, align, char_space, role, token)

    def para(self, x, y, lines, size, weight="regular", color=None, lh=1.42,
             char_space=0.0, role="text", token=None):
        return self.doc.paragraph(x, y, lines, size, weight, color, "left", lh,
                                  char_space, role, token)


# --------------------------------------------------------------------------- chrome
def _chrome(ctx: Ctx):
    """Page field, hero tonal art, sand bracket bar, brand accent."""
    c, s = ctx.c, ctx.size
    b = _b(s)
    ctx.rect(-b, -b, s.page_width, s.page_height, fill=c("navy-deep"), role="background")

    art_top = s.stand_floor
    art_bottom = s.hero_bottom - ART_FADE
    ctx.doc.add(ImageEl(
        path="art/hero-field-%s-print.jpg" % s.id, x=-b, y=art_bottom,
        w=s.page_width, h=art_top - art_bottom, dpi=200.0, role="art",
        note="hero tonal field, DeviceCMYK, 200 dpi at final size"))
    ctx.doc.add(ImageEl(
        path="art/hero-field-%s-screen.jpg" % s.id, x=-b, y=art_bottom,
        w=s.page_width, h=art_top - art_bottom, dpi=200.0, role="art-preview",
        note="sRGB twin of the print field, used by the SVG source"))

    bar_h = s.page_height - (s.stand_floor + b)
    ctx.rect(-b, s.stand_floor, s.page_width, bar_h, fill=c("sand"), role="art")
    ctx.rect(s.width - ctx.m - 26, s.stand_floor + 36, 26, 26, fill=c("orange"), role="art")

    calm = (ctx.m - 12, s.hero_bottom + 30, ctx.m + ctx.cw * 0.74, s.stand_floor - 8)
    return calm


def _motif(ctx: Ctx, kind: str):
    """Vector motif; always right of the text column, inside the hero band."""
    c, s = ctx.c, ctx.size
    b = _b(s)
    x1, y1 = s.width + b, s.stand_floor
    if kind == "rings":
        cx, cy = x1 + 40.0, y1 + 40.0
        for r in (150.0, 230.0):
            ctx.doc.add(Circle(cx, cy, r, fill=None, stroke=c("sand-dim"), lw=3.0, role="art"))
        ctx.doc.add(Arc(cx, cy, 190.0, 180, 270, c("orange"), 4.5, role="art"))
        for ang in (206, 232, 258):
            ax = cx + math.cos(math.radians(ang)) * 230.0
            ay = cy + math.sin(math.radians(ang)) * 230.0
            ctx.doc.add(Circle(ax, ay, 6.5, fill=c("sand"), stroke=None, role="art"))
    elif kind == "ribbon":
        x0 = s.width - 250.0
        y0 = y1 - 250.0
        ctx.doc.add(Polyline([(x0, y1), (x0 + 34, y1), (x1, y0 + 34), (x1, y0)],
                             closed=True, fill=c("sand-dim"), stroke=None, role="art"))
        ctx.doc.add(Line(x0 - 24, y1, x1 - 24, y0, c("orange"), 5.0, role="art"))
        ctx.doc.add(Line(x0 + 56, y1, x1 + 56, y0, c("sand-dim"), 2.0, role="art"))
    elif kind == "columns":
        # bars standing on the hero baseline, bottom-right of the hero band
        base = s.hero_bottom
        cursor = s.width + b - 26.0
        for w, h, ink in ((14, 150, "sand-dim"), (18, 200, "sand-dim"),
                          (18, 250, "sand-dim"), (34, 300, "orange"), (18, 190, "sand-dim")):
            cursor -= w
            ctx.rect(cursor, base, w, h, fill=c(ink), role="art")
            cursor -= 16.0
    else:
        raise SystemExit("unknown motif %r" % (kind,))


# --------------------------------------------------------------------------- pieces
def _section(ctx: Ctx, y: float, label: str):
    size = ctx.brand.size("section")
    ctx.text(ctx.m, y, label, size, "bold", ctx.c("sand"), role="label")
    ctx.rect(ctx.m, y - size * 0.55, 64, 4.5, fill=ctx.c("orange"), role="rule")
    return y


def _qr_block(ctx: Ctx, x, y, size_qr, label_lines, seed=2729, label_side="left"):
    """QR placeholder on a light panel, with its short caption beside or above."""
    c = ctx.c
    pad = size_qr * 0.06
    ctx.rect(x - pad, y - pad, size_qr + 2 * pad, size_qr + 2 * pad,
             fill=c("sand-panel"), role="panel")
    ctx.doc.add(QrEl(x, y, size_qr, fg=c("navy"), bg=None, quiet_modules=1, seed=seed))
    micro = ctx.brand.size("micro")
    step = micro * 1.42
    for i, line in enumerate(label_lines):
        if label_side == "left":
            ly = y + size_qr * 0.62 - i * step
            ctx.text(x - pad - 22, ly, line, micro, "medium", c("sand"), align="right", role="label")
        else:  # above the panel, stacked so the last line clears the quiet zone
            ly = y + size_qr + pad + 34 + (len(label_lines) - 1 - i) * step
            ctx.text(x + size_qr, ly, line, micro, "medium", c("sand"), align="right", role="label")


def pad_gap(size_qr: float) -> float:
    """Vertical gap between a QR panel and a caption line above it."""
    return size_qr * 0.06 + 34.0


def _tag_chip(ctx: Ctx, x, y, label, active):
    size = ctx.brand.size("tag")
    w = T.width_mm(label, "medium", size) + 54
    h = size * 1.72
    ctx.rect(x, y, w, h, fill=ctx.c("orange") if active else None,
             stroke=None if active else ctx.c("sand-dim"), lw=2.0, radius=h / 2, role="panel")
    ctx.text(x + w / 2, y + h * 0.5 - size * 0.36, label, size, "medium",
             ctx.c("paper") if active else ctx.c("sand-dim"), align="center", role="label")
    return w


def _hero_head(ctx: Ctx, kicker, h1, lead_lines, h1_size, motif):
    """Shared hero typography: kicker, headline on one line, lead paragraph."""
    c, s, brand = ctx.c, ctx.size, ctx.brand
    m = ctx.m
    ctx.text(m, s.stand_floor - 48, kicker, brand.size("kicker"), "medium",
             c("sand-dim"), char_space=3.2, role="label")
    ctx.text(m, s.hero_bottom + 335, h1[0], h1_size, "bold", c("sand"),
             role="headline", token="brand_placeholder")
    ctx.para(m, s.hero_bottom + 208, lead_lines, brand.size("lead"), "regular",
             c("sand"), lh=1.40, role="body")
    _motif(ctx, motif)


# --------------------------------------------------------------------------- 1. intro
def build_intro(ctx: Ctx, copy: dict, member_count=None):
    c, s, brand = ctx.c, ctx.size, ctx.brand
    m, cw = ctx.m, ctx.cw
    d = copy["intro"]
    _hero_head(ctx, d["kicker"], d["h1_lines"], d["lead_lines"], brand.size("h1_intro"), "rings")

    _section(ctx, s.hero_bottom - 112, d["services_title"])
    grid_top = s.hero_bottom - 190
    gap, card_h = 28.0, 236.0
    card_w = (cw - gap) / 2
    for i, service in enumerate(d["services"]):
        row, col = divmod(i, 2)
        x = m + col * (card_w + gap)
        top = grid_top - row * (card_h + 20)
        ctx.rect(x, top - card_h, card_w, card_h, fill=c("navy-soft"), role="panel")
        ctx.rect(x, top - card_h, 6, card_h, fill=c("orange") if i == 3 else c("navy-line"), role="panel")
        icons.draw(ctx.doc, service["icon"], x + 26, top - 84, 56, c("sand"), lw=3.2)
        ctx.text(x + 26, top - 118, service["name"], brand.size("item_title"), "bold",
                 c("sand"), role="label")
        ctx.para(x + 26, top - 166, service["desc_lines"], brand.size("micro"), "regular",
                 c("sand-dim"), lh=1.38, role="body")
    grid_bottom = grid_top - 2 * card_h - 20

    strip_h = 190.0
    strip_y = grid_bottom - 66 - strip_h
    ctx.rect(m, strip_y, cw, strip_h, fill=c("sand-panel"), role="panel")
    ctx.rect(m, strip_y, 10, strip_h, fill=c("orange"), role="panel")
    ctx.text(m + 40, strip_y + strip_h - 44, d["scale"]["label"], brand.size("micro"),
             "medium", c("navy"), role="label")
    # merge field: the copy keeps {{member_count}}, the build substitutes it only
    # when a value is supplied (tools/build.py --member-count 120).
    scale_line = spec.render_member_count(d["scale"]["line"], member_count)
    scale_size = _fit_size(scale_line, SCALE_STEPS, cw - 64)
    ctx.text(m + 40, strip_y + 48, scale_line, scale_size, "bold",
             c("navy"), role="variable", token=d["scale"]["token"])

    ch_y = strip_y - 56
    ctx.para(m, ch_y, d["channel_lines"], brand.size("micro"), "regular", c("sand-dim"),
             lh=1.45, role="body")

    qr = 170.0
    qx = m + cw - qr
    _qr_block(ctx, qx, s.bottom_ceiling + 16, qr, [], seed=2729)
    return d


# --------------------------------------------------------------------------- 2. recruit
def build_recruit(ctx: Ctx, copy: dict):
    c, s, brand = ctx.c, ctx.size, ctx.brand
    m, cw = ctx.m, ctx.cw
    d = copy["recruit"]
    _hero_head(ctx, d["kicker"], d["h1_lines"], d["lead_lines"], brand.size("h1_recruit"), "ribbon")

    # five benefits --------------------------------------------------------
    _section(ctx, s.hero_bottom - 108, d["benefits_title"])
    top = s.hero_bottom - 178
    row_h = 76.0
    for i, benefit in enumerate(d["benefits"]):
        row_top = top - i * row_h
        ctx.text(m, row_top - 52, "%02d" % (i + 1), brand.size("num"), "bold",
                 c("orange-dim"), role="label")
        ctx.text(m + 92, row_top - 52, benefit, brand.size("body"), "medium",
                 c("sand"), role="body")
        if i:
            ctx.rule(m, row_top + row_h, m + cw, row_top + row_h, c("navy-line"), 1.0)
    benefits_bottom = top - 5 * row_h

    # three company profiles, with the consult QR beside them --------------
    y2 = _section(ctx, benefits_bottom - 52, d["profiles_title"])
    prows = y2 - 58
    qr = 170.0
    qx = m + cw - qr
    for i, profile in enumerate(d["profiles"]):
        row_top = prows - i * 92
        ctx.text(m, row_top - 44, profile["no"], brand.size("body"), "bold",
                 c("orange-dim"), role="label")
        ctx.text(m + 76, row_top - 44, profile["title"], brand.size("row_title"), "bold",
                 c("sand"), role="label")
        ctx.text(m + 76, row_top - 88, profile["desc"], brand.size("micro"), "regular",
                 c("sand-dim"), role="body")
    prof_bottom = prows - 3 * 92

    qy = prows - qr - 10
    _qr_block(ctx, qx, qy, qr, [], seed=4102)
    ctx.text(qx + qr, qy - 62, d["consult"]["line"], brand.size("lead_small") * 0.9,
             "medium", c("sand"), align="right", role="label")

    # four-step flow -------------------------------------------------------
    y3 = _section(ctx, prof_bottom - 48, d["flow_title"])
    col_w = cw / 4
    r = 26.0
    cy = y3 - 46
    for i, step in enumerate(d["flow"]):
        cx = m + col_w * i + col_w / 2
        ctx.doc.add(Circle(cx, cy, r, fill=None,
                           stroke=c("orange") if i == 3 else c("sand-dim"), lw=3.0, role="icon"))
        ctx.text(cx, cy - 14, str(i + 1), brand.size("flow_num"), "bold",
                 c("orange") if i == 3 else c("sand"), align="center", role="label")
        ctx.text(cx, cy - r - 36, step, brand.size("micro"), "medium", c("sand"),
                 align="center", role="label")
        if i < 3:
            ctx.rule(cx + r + 10, cy, m + col_w * (i + 1) + col_w / 2 - r - 10, cy,
                     c("navy-line"), 1.4)
    return d


# --------------------------------------------------------------------------- 3. activity
def build_activity(ctx: Ctx, copy: dict, tag: str):
    c, s, brand = ctx.c, ctx.size, ctx.brand
    m, cw = ctx.m, ctx.cw
    d = copy["activity"]
    closed = tag == "闭门会"

    ctx.text(m, s.stand_floor - 48, d["kicker"], brand.size("kicker"), "medium",
             c("sand-dim"), char_space=3.2, role="label")
    tx = m
    for label in d["tags"]:
        tx += _tag_chip(ctx, tx, s.hero_bottom + 422, label, label == tag) + 16

    ctx.text(m, s.hero_bottom + 335, d["event_name_lines"][0], brand.size("h1_activity"),
             "bold", c("sand"), role="headline", token="event_name")
    ctx.text(m, s.hero_bottom + 258, d["event_series"], brand.size("lead_small"), "regular",
             c("orange"), role="label")
    ctx.para(m, s.hero_bottom + 182, d["event_time_lines"], brand.size("lead_small"), "medium",
             c("sand"), lh=1.42, role="variable", token="event_time")
    ctx.text(m, s.hero_bottom + 74, d["venue"], brand.size("micro"), "regular",
             c("sand-dim"), role="body")
    _motif(ctx, "columns")

    _section(ctx, s.hero_bottom - 108, d["agenda_title"])
    top = s.hero_bottom - 178
    row_h = 104.0
    for i, (when, what) in enumerate(d["agenda"]):
        row_top = top - i * row_h
        ctx.text(m, row_top - 62, when, brand.size("body"), "bold", c("orange"), role="label")
        ctx.text(m + 138, row_top - 62, what, brand.size("body"), "medium", c("sand"),
                 role="body", token="agenda")
        if i:
            ctx.rule(m, row_top + row_h, m + cw, row_top + row_h, c("navy-line"), 1.0)
    agenda_bottom = top - 4 * row_h

    y2 = _section(ctx, agenda_bottom - 56,
                  d["closed_title"] if closed else d["guests_title"])
    if closed:
        box_h = 226.0
        box_top = y2 - 46
        ctx.rect(m, box_top - box_h, cw, box_h, fill=None, stroke=c("sand-dim"),
                 lw=2.0, role="panel")
        ctx.para(m + 36, box_top - 66, d["closed_note_lines"],
                 brand.size("lead_small") * 0.88, "medium", c("sand"), lh=1.5, role="body")
        ctx.text(m + 36, box_top - 190, d["closed_notice"], brand.size("micro"),
                 "regular", c("sand-dim"), role="body")
    else:
        grows = y2 - 56
        for i, guest in enumerate(d["guests"]):
            row_top = grows - i * 66
            ctx.text(m, row_top - 42, guest["name"], brand.size("item_title"), "bold",
                     c("sand"), role="label")
            ctx.text(m + 176, row_top - 42, guest["role"], brand.size("micro"), "regular",
                     c("sand-dim"), role="body")

    qr = 170.0
    qx = m + cw - qr
    _qr_block(ctx, qx, s.bottom_ceiling + 18, qr, d["qr"]["label_lines"], seed=3301)
    return d


BUILDERS = {"intro": build_intro, "recruit": build_recruit, "activity": build_activity}


def build(brand, size, copy, variant: str, tag: str | None = None,
          member_count=None) -> Document:
    if variant == "intro":
        title, doc_id = "平台介绍", "intro"
    elif variant == "recruit":
        title, doc_id = "会员招募", "recruit"
    elif variant == "activity":
        title = "活动通用"
        doc_id = "activity-" + ("closed" if tag == "闭门会" else
                                "member" if tag == "会员专享" else "public")
    else:
        raise SystemExit("unknown variant %r" % (variant,))

    doc = Document(doc_id, variant, size,
                   title="%s %s" % (copy["meta"]["brand_placeholder"], title),
                   subtitle=variant, tag=tag)
    doc.notes.append("虚构演示物料；品牌位使用占位名「会员空间平台」，会员数量为变量 N。")
    ctx = Ctx(doc, brand, size)
    _chrome(ctx)
    if variant == "activity":
        BUILDERS[variant](ctx, copy, tag)
    elif variant == "intro":
        BUILDERS[variant](ctx, copy, member_count)
    else:
        BUILDERS[variant](ctx, copy)
    _check(doc, brand, size)
    return doc


def _check(doc: Document, brand, size):
    """Fail fast on copy that leaves its zone or collides with other copy."""
    texts = doc.texts()
    for t in texts:
        if t.size < brand.min_em - 1e-6:
            raise SystemExit("[%s/%s] %r uses %s mm em, below the %s mm floor"
                             % (doc.id, size.id, t.content, t.size, brand.min_em))
        x0, y0, x1, y1 = t.bbox()
        if t.role == "label" and t.align == "center":
            pass
        if x0 < size.margin - 16 or x1 > size.width - size.margin + 16:
            raise SystemExit("[%s/%s] text leaves the side margins: %r %.1f..%.1f"
                             % (doc.id, size.id, t.content, x0, x1))
        if y1 > size.stand_floor:
            raise SystemExit("[%s/%s] text enters the bracket band: %r top %.1f"
                             % (doc.id, size.id, t.content, y1))
        if y0 < size.bottom_ceiling + size.bleed:
            raise SystemExit("[%s/%s] text enters the keep-clear band: %r bottom %.1f"
                             % (doc.id, size.id, t.content, y0))
        if x1 < -size.bleed or x0 > size.width + size.bleed:
            raise SystemExit("[%s/%s] text off page: %r" % (doc.id, size.id, t.content))
    # copy must never overlap other copy
    boxes = [(t, t.bbox()) for t in texts]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, ab = boxes[i]
            b, bb = boxes[j]
            overlap_x = min(ab[2], bb[2]) - max(ab[0], bb[0])
            overlap_y = min(ab[3], bb[3]) - max(ab[1], bb[1])
            if overlap_x > 1.0 and overlap_y > 1.0:
                raise SystemExit("[%s/%s] copy overlaps: %r <> %r (%.1f x %.1f mm)"
                                 % (doc.id, size.id, a.content, b.content, overlap_x, overlap_y))


def build_all(brand, sizes, copy, member_count=None) -> list:
    if member_count is None:
        member_count = spec.MEMBER_COUNT_OVERRIDE
    docs = []
    for size in sizes:
        docs.append(build(brand, size, copy, "intro", member_count=member_count))
        docs.append(build(brand, size, copy, "recruit"))
        for tag in ("公开活动", "会员专享", "闭门会"):
            docs.append(build(brand, size, copy, "activity", tag=tag))
    return docs

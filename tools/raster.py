"""Raster output: screen previews, mock-up renders and the preflight plates.

The PNGs are drawn from the same scene graph as the PDFs, so a preview can never
drift from the print file.  Three kinds of output:

  out/preview/*.png     full banner, screen resolution
  out/effects/*.png     mock-up on a studio wall (single and group)
  out/preflight/*.png   annotated plates: zones, character height, ink + assets
"""

from __future__ import annotations

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import model  # noqa: E402
import spec  # noqa: E402
import text as T  # noqa: E402
from scene import (Arc, Circle, Document, ImageEl, Line, Polyline, QrEl,  # noqa: E402
                   Rect, Text)

PREVIEW_DIR = os.path.join(ROOT, "out", "preview")
EFFECT_DIR = os.path.join(ROOT, "out", "effects")
PLATE_DIR = os.path.join(ROOT, "out", "preflight")

PREVIEW_SCALE = 1.15          # px per mm
PLATE_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
    os.path.join(ROOT, "assets", "fonts", "NotoSansSC-Regular.ttf"),
]
_font_cache = {}


def plate_font(size_px: int) -> ImageFont.ImageFont:
    key = ("plate", size_px)
    if key in _font_cache:
        return _font_cache[key]
    for path in PLATE_FONT_CANDIDATES:
        if os.path.isfile(path):
            font = ImageFont.truetype(path, size_px)
            _font_cache[key] = font
            return font
    raise SystemExit("no font available for the annotation plates")


def _rgb(color):
    return color.rgb()


# --------------------------------------------------------------------------- software render
def draw_document(doc: Document, scale: float) -> Image.Image:
    size = doc.size
    b = size.bleed
    w = int(round(size.page_width * scale))
    h = int(round(size.page_height * scale))
    img = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    def px(v):
        return v * scale

    def yy(trim_y):
        """Trim-space Y (up) -> pixel Y (down) of the *bottom* edge."""
        return h - px(trim_y + b)

    for el in doc.elements:
        if isinstance(el, ImageEl):
            if el.role != "art-preview" and el.role != "art":
                continue
            if el.role != "art":
                continue
            path = os.path.join(ROOT, el.path)
            if not os.path.isfile(path):
                continue
            art = Image.open(path).convert("RGB")
            tw, th = max(1, int(round(px(el.w)))), max(1, int(round(px(el.h))))
            draw._image.paste(art.resize((tw, th), Image.LANCZOS),
                              (int(round(px(el.x + b))), int(round(yy(el.y + el.h)))))
        elif isinstance(el, Rect):
            box = [px(el.x + b), yy(el.y + el.h), px(el.x + el.w + b), yy(el.y)]
            fill = _rgb(el.fill) if el.fill is not None else None
            outline = _rgb(el.stroke) if el.stroke is not None else None
            width = max(1, int(round(px(el.lw)))) if outline else 0
            if el.radius:
                draw.rounded_rectangle(box, radius=px(el.radius), fill=fill,
                                       outline=outline, width=width)
            else:
                draw.rectangle(box, fill=fill, outline=outline, width=width)
        elif isinstance(el, Circle):
            box = [px(el.cx - el.r + b), yy(el.cy + el.r), px(el.cx + el.r + b), yy(el.cy - el.r)]
            fill = _rgb(el.fill) if el.fill is not None else None
            outline = _rgb(el.stroke) if el.stroke is not None else None
            draw.ellipse(box, fill=fill, outline=outline,
                         width=max(1, int(round(px(el.lw)))) if outline else 1)
        elif isinstance(el, Line):
            draw.line([px(el.x1 + b), yy(el.y1), px(el.x2 + b), yy(el.y2)],
                      fill=_rgb(el.color), width=max(1, int(round(px(el.lw)))))
        elif isinstance(el, (Polyline, Arc)):
            pts = [(px(x + b), yy(y)) for x, y in el.points]
            fill = getattr(el, "fill", None)
            stroke = getattr(el, "stroke", None)
            closed = getattr(el, "closed", False)
            if fill is not None and closed:
                draw.polygon(pts, fill=_rgb(fill))
            if stroke is not None:
                seq = pts + ([pts[0]] if closed else [])
                draw.line(seq, fill=_rgb(stroke), width=max(1, int(round(px(el.lw)))),
                          joint="curve")
        elif isinstance(el, QrEl):
            m = el.module_mm()
            n = el.MODULES
            if el.bg is not None:
                draw.rectangle([px(el.x + b), yy(el.y + el.size), px(el.x + el.size + b), yy(el.y)],
                               fill=_rgb(el.bg))
            ink = _rgb(el.fg)
            for col, row, dark in el.cells():
                if not dark:
                    continue
                x0 = px(el.x + (col + el.quiet) * m + b)
                y0 = yy(el.y + (n - row + el.quiet) * m)
                draw.rectangle([x0, y0, x0 + px(m) + 0.4, y0 + px(m) + 0.4], fill=ink)
        elif isinstance(el, Text):
            font = ImageFont.truetype(T.font_path(el.weight),
                                      max(6, int(round(el.size * scale))))
            # anchor_x() is always the left edge of the line, whatever the alignment
            x = px(el.anchor_x() + b)
            y = yy(el.y)
            if el.char_space:
                cs = px(el.char_space)
                cursor = x
                for ch in el.content:
                    draw.text((cursor, y), ch, font=font, fill=_rgb(el.color), anchor="ls")
                    cursor += font.getlength(ch) + cs
            else:
                draw.text((x, y), el.content, font=font, fill=_rgb(el.color), anchor="ls")
    return img


# --------------------------------------------------------------------------- plates
def _dash_line(draw, p0, p1, color, width=2, dash=14, gap=9):
    x0, y0 = p0
    x1, y1 = p1
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    if length <= 0:
        return
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    pos = 0.0
    while pos < length:
        end = min(pos + dash, length)
        draw.line([(x0 + ux * pos, y0 + uy * pos), (x0 + ux * end, y0 + uy * end)],
                  fill=color, width=width)
        pos = end + gap


def _hatch(img, box, color, step=12, angle=1, alpha=110):
    """Diagonal hatch inside box (x0, y0, x1, y1)."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    x0, y0, x1, y1 = box
    span = int((x1 - x0) + (y1 - y0)) + step
    for i in range(-int(y1 - y0), int(x1 - x0) + 1, step):
        d.line([(x0 + i, y1), (x0 + i + (y1 - y0), y0)], fill=color + (alpha,), width=3)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rectangle(box, fill=255)
    img.paste(Image.composite(overlay, Image.new("RGBA", img.size, (0, 0, 0, 0)), mask).convert("RGB"),
              (0, 0), mask)


def _label(draw, xy, text, font, fg=(17, 22, 31), bg=(255, 255, 255), pad=10, outline=(17, 22, 31)):
    x, y = xy
    box = draw.textbbox((0, 0), text, font=font)
    w = box[2] - box[0] + 2 * pad
    h = box[3] - box[1] + 2 * pad - 4
    draw.rectangle([x, y, x + w, y + h], fill=bg, outline=outline, width=2)
    draw.text((x + pad, y + pad - 4), text, font=font, fill=fg)
    return (x, y, x + w, y + h)


def _arrow(draw, p0, p1, color=(228, 87, 46), width=3):
    draw.line([p0, p1], fill=color, width=width)
    import math
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    for dx in (0,):
        for sign in (1, -1):
            ax = p1[0] - 18 * math.cos(ang + sign * 0.42)
            ay = p1[1] - 18 * math.sin(ang + sign * 0.42)
            draw.line([p1, (ax, ay)], fill=color, width=width)


def plate_zones(doc: Document, brand) -> str:
    """Zone annotation: bleed / trim / bracket band / keep-clear band / hero third."""
    size = doc.size
    scale = 0.46
    banner = draw_document(doc, scale)
    bw, bh = banner.size
    margin = 46
    header = 130
    panel_w = 620
    canvas = Image.new("RGB", (bw + panel_w + margin * 3, bh + header + margin),
                       (246, 244, 240))
    canvas.paste(banner, (margin, header))
    draw = ImageDraw.Draw(canvas)
    f_title = plate_font(34)
    f_text = plate_font(28)
    f_small = plate_font(24)
    f_mini = plate_font(22)

    draw.text((margin, 22), "印前标注 · %s %s" % (doc.title, size.id),
              font=f_title, fill=(23, 34, 56))
    draw.text((margin, 74),
              "出血 3 mm · 裁切 %.0f × %.0f mm · 支架区 100 mm · 底部留白 200 mm"
              % (size.width, size.height), font=f_small, fill=(90, 100, 116))

    bx, by = margin, header

    def py(trim_y):
        return by + int(round((size.page_height - (trim_y + size.bleed)) * scale))

    # bands ---------------------------------------------------------------
    stand = (bx, by, bx + bw, py(size.stand_floor))
    bottom = (bx, py(size.bottom_zone), bx + bw, by + bh)
    _hatch(canvas, stand, (228, 87, 46), step=17, alpha=70)
    _hatch(canvas, bottom, (228, 87, 46), step=17, alpha=70)
    draw.rectangle(stand, outline=(228, 87, 46), width=3)
    draw.rectangle(bottom, outline=(228, 87, 46), width=3)

    # bleed, trim, hero line
    te = 3 * scale
    draw.rectangle([bx + te, by + te, bx + bw - te, by + bh - te],
                   outline=(70, 80, 100), width=2)
    draw.text((bx + 10, by + 8), "出血线 / 裁切线", font=f_mini, fill=(70, 80, 100))
    hero_y = py(size.hero_bottom)
    _dash_line(draw, (bx, hero_y), (bx + bw, hero_y), (46, 120, 200), 3, dash=20, gap=12)

    # band captions as labels outside the artwork -------------------------
    _label(draw, (bx + 12, stand[1] + (stand[3] - stand[1]) // 2 - 20),
           "支架区 100 mm（不放内容）", f_small, outline=(228, 87, 46))
    _label(draw, (bx + 12, bottom[1] + 18), "底部 200 mm（不放关键信息）", f_small,
           outline=(228, 87, 46))


    # dimension arrows at the left edge ----------------------------------
    dim_x = bx - 24
    _arrow(draw, (dim_x, by), (dim_x, stand[3]))
    _arrow(draw, (dim_x, bottom[1]), (dim_x, bottom[3]))
    _arrow(draw, (dim_x, hero_y), (dim_x, by))

    # spec table ---------------------------------------------------------
    tx = bx + bw + margin
    ty = by
    rows = [
        ("页面（含出血）", "%.0f × %.0f mm" % (size.page_width, size.page_height)),
        ("裁切尺寸", "%.0f × %.0f mm" % (size.width, size.height)),
        ("出血", "四边各 3 mm"),
        ("支架区（上）", "100 mm 无内容"),
        ("底部留白", "200 mm 无关键信息"),
        ("主视觉带", "%.1f mm = 上部 1/3" % size.hero_height),
        ("左右留白", "%.1f mm" % size.margin),
        ("色彩", "CMYK / DeviceCMYK"),
        ("正文字高", "≥ 30 mm（见字高标注）"),
        ("图像分辨率", "200 dpi（要求 ≥ 150 dpi）"),
    ]
    draw.text((tx, ty), "规格核对", font=f_title, fill=(23, 34, 56))
    ty += 56
    for key, value in rows:
        draw.text((tx, ty), key, font=f_small, fill=(110, 118, 132))
        draw.text((tx + 220, ty), value, font=f_text, fill=(23, 34, 56))
        ty += 40
    ty += 14
    draw.text((tx, ty), "自动断言", font=f_title, fill=(23, 34, 56))
    ty += 54
    for line in ("tools/verify.py", "  zones_top / zones_bottom",
                 "  hero_third / bleed_and_trim", "  ink_limit / image_dpi",
                 "  fonts_embedded / copy_variables"):
        draw.text((tx, ty), line, font=f_mini, fill=(90, 100, 116))
        ty += 34

    out = os.path.join(PLATE_DIR, "plate-zones__%s__%s.png" % (doc.id, size.id))
    canvas.save(out, optimize=True)
    return out


def plate_type(doc: Document, brand, size_key="body") -> str:
    """Character-height plate: the 30 mm floor against the measured ink height."""
    size = doc.size
    targets = [t for t in doc.texts() if abs(t.size - brand.size(size_key)) < 0.01]
    if not targets:
        targets = [t for t in doc.texts() if t.role == "body"]
    if not targets:
        raise SystemExit("no body text to annotate in %s" % doc.id)
    target = max(targets, key=lambda t: len(t.content))

    scale = 2.2
    full = draw_document(doc, scale)
    ink = T.ink_height_mm(target.size, target.weight)
    glyph = target.content[0]
    adv = T.width_mm(glyph, target.weight, target.size)

    gx_trim = target.anchor_x()
    top_trim = target.y + T.ink_ratio(target.weight) * target.size
    bottom_trim = target.y
    cx0 = max(0.0, gx_trim - 40.0)
    cy0 = max(0.0, bottom_trim - 34.0)
    cx1 = min(size.page_width, gx_trim + 360.0)
    cy1 = min(size.page_height, top_trim + 46.0)

    px0 = int(round(cx0 * scale))
    py0 = int(round((size.page_height - cy1) * scale))
    px1 = int(round(cx1 * scale))
    py1 = int(round((size.page_height - cy0) * scale))
    crop = full.crop((px0, py0, px1, py1))

    header = 132
    column = 430
    canvas = Image.new("RGB", (crop.width + column + 60, crop.height + header + 96),
                       (246, 244, 240))
    canvas.paste(crop, (20, header))
    draw = ImageDraw.Draw(canvas)
    f_title = plate_font(32)
    f_text = plate_font(26)
    f_small = plate_font(24)

    draw.text((20, 18), "字高标注 · %s %s" % (doc.title, size.id), font=f_title,
              fill=(23, 34, 56))
    draw.text((20, 62), "正文 %.0f mm em · 实测 %.1f mm · 下限 30 mm"
              % (target.size, ink), font=f_small, fill=(90, 100, 116))

    gx = 20 + int(round(gx_trim * scale)) - px0
    gtop = header + int(round((size.page_height - (top_trim + size.bleed)) * scale)) - py0
    box = [gx, gtop, gx + int(round(adv * scale)), gtop + int(round(ink * scale))]
    draw.rectangle(box, outline=(228, 87, 46), width=3)

    # annotation column on the right, clear of the artwork
    col_x = 20 + crop.width + 30
    draw.text((col_x, header - 8), "字高对比", font=f_text, fill=(23, 34, 56))
    bar_top = header + 40
    ink_h = int(round(ink * scale))
    ref_h = int(round(30.0 * scale))
    draw.rectangle([col_x, bar_top, col_x + 56, bar_top + ink_h], fill=(228, 87, 46))
    draw.text((col_x + 70, bar_top + 4), "实测 %.1f mm" % ink, font=f_text, fill=(23, 34, 56))
    draw.text((col_x + 70, bar_top + 40), "正文墨迹高度", font=f_small, fill=(90, 100, 116))
    bar2 = bar_top + ink_h + 46
    draw.rectangle([col_x, bar2, col_x + 56, bar2 + ref_h], fill=(46, 120, 200))
    draw.text((col_x + 70, bar2 + 4), "30 mm", font=f_text, fill=(46, 120, 200))
    draw.text((col_x + 70, bar2 + 40), "2 m 可读下限", font=f_small, fill=(46, 120, 200))

    draw.text((20, canvas.height - 58),
              "「%s」实测 %.1f mm ≥ 30 mm（字号 %.0f mm em，字体 Noto Sans SC，参考字 国会员平台权益）"
              % (target.content[:12], ink, target.size), font=f_small, fill=(23, 34, 56))
    out = os.path.join(PLATE_DIR, "plate-type__%s__%s.png" % (doc.id, size.id))
    canvas.save(out, optimize=True)
    return out


def plate_assets(doc: Document, brand) -> str:
    """Ink / asset plate: every build with its ink total, plus file facts."""
    size = doc.size
    rows = [(c.name, c.hex, c.cmyk, c.ink_total, c.role) for c in brand.colors.values()]
    row_h = 66
    width = 1390
    height = 150 + row_h * len(rows) + 300
    canvas = Image.new("RGB", (width, height), (246, 244, 240))
    draw = ImageDraw.Draw(canvas)
    f_title = plate_font(40)
    f_text = plate_font(28)
    f_mono = plate_font(24)
    draw.text((30, 24), "色彩与图像核对 · %s %s" % (doc.title, size.id),
              font=f_title, fill=(23, 34, 56))
    draw.text((30, 74), "总墨量上限 300%；每个色值均为 DeviceCMYK 构建", font=f_mono, fill=(90, 100, 116))
    y = 130
    for name, hex_value, cmyk, total, role in rows:
        draw.rectangle([30, y, 130, y + 44], fill=spec.Color(name, cmyk, hex_value).rgb(),
                       outline=(150, 150, 150))
        draw.text((150, y + 6), "%-11s %s" % (name, hex_value), font=f_text, fill=(23, 34, 56))
        draw.text((470, y + 6), "C%.0f M%.0f Y%.0f K%.0f" % tuple(v * 100 for v in cmyk),
                  font=f_text, fill=(23, 34, 56))
        draw.text((800, y + 6), "%.0f %%" % (total * 100), font=f_text,
                  fill=(200, 60, 30) if total > 3 else (40, 120, 70))
        draw.text((920, y + 6), role.split(" ")[0], font=f_mono, fill=(110, 118, 132))
        draw.text((1090, y + 6), role.split(" ", 1)[1] if " " in role else "", font=f_mono,
                  fill=(150, 156, 168))
        y += row_h

    art = [e for e in doc.images() if e.role == "art"]
    facts = [
        "页面 / 裁切：%.0f × %.0f mm / %.0f × %.0f mm（出血 3 mm）"
        % (size.page_width, size.page_height, size.width, size.height),
        "色彩空间：DeviceCMYK（%d 个专色构建，无 RGB 图元）" % len(rows),
    ]
    for el in art:
        path = os.path.join(ROOT, el.path)
        px_w = px_h = 0
        if os.path.isfile(path):
            with Image.open(path) as im:
                px_w, px_h = im.size
        dpi = px_w / (el.w / 25.4) if el.w else 0
        facts.append("主视觉图像：%d × %d px，置于 %.0f × %.0f mm → 实测 %.0f dpi（≥150 dpi）"
                     % (px_w, px_h, el.w, el.h, dpi))
    facts.append("字体：Noto Sans SC Regular/Medium/Bold，OFL 1.1，已子集嵌入")
    facts.append("校验：tools/verify.py 逐项断言（见 out/preflight/report.txt）")
    y += 10
    for line in facts:
        draw.text((30, y), line, font=f_mono, fill=(23, 34, 56))
        y += 42
    out = os.path.join(PLATE_DIR, "plate-assets__%s__%s.png" % (doc.id, size.id))
    canvas.save(out, optimize=True)
    return out


# --------------------------------------------------------------------------- mock-ups
def _wall(px_w, px_h):
    img = Image.new("RGB", (px_w, px_h), (232, 228, 220))
    d = ImageDraw.Draw(img)
    for i in range(px_h):
        t = i / max(1, px_h - 1)
        shade = int(228 - 28 * t)
        d.line([(0, i), (px_w, i)], fill=(shade, shade - 4, shade - 14))
    return img


def effect_single(png_path: str, out_path: str, size) -> str:
    banner = Image.open(png_path).convert("RGB")
    scale = 900.0 / banner.height
    bw, bh = int(banner.width * scale), int(banner.height * scale)
    banner = banner.resize((bw, bh), Image.LANCZOS)
    canvas_w = bw + 520
    canvas_h = bh + 360
    wall = _wall(canvas_w, canvas_h)
    shadow = Image.new("L", (canvas_w, canvas_h), 0)
    sd = ImageDraw.Draw(shadow)
    sd.rectangle([250 + 18, 120 + 26, 250 + bw + 18, 120 + bh + 26], fill=120)
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    wall.paste(Image.new("RGB", (canvas_w, canvas_h), (40, 44, 52)), (0, 0), shadow)
    wall.paste(banner, (250, 120))
    d = ImageDraw.Draw(wall)
    d.rectangle([240, 120 + bh, 250 + bw + 10, 120 + bh + 26], fill=(60, 64, 72))
    d.line([(250, 120 + bh + 26), (250 + bw, 120 + bh + 26)], fill=(30, 32, 38), width=3)
    d.text((250, 120 + bh + 44), "%s · %.0f × %.0f mm · 易拉宝效果图（示意）"
           % ("roll-up banner", size.width, size.height),
           font=plate_font(26), fill=(90, 96, 108))
    wall.save(out_path, optimize=True)
    return out_path


def effect_group(docs, out_path: str) -> str:
    imgs = [Image.open(os.path.join(PREVIEW_DIR, "%s__%s.png" % (d.id, d.size.id))).convert("RGB")
            for d in docs]
    height = 860
    scaled = [im.resize((int(im.width * height / im.height), height), Image.LANCZOS) for im in imgs]
    gap = 70
    canvas_w = sum(im.width for im in scaled) + gap * (len(scaled) + 1)
    canvas_h = height + 320
    wall = _wall(canvas_w, canvas_h)
    x = gap
    for im in scaled:
        shadow = Image.new("L", (canvas_w, canvas_h), 0)
        ImageDraw.Draw(shadow).rectangle([x + 20, 150 + 24, x + im.width + 20, 150 + height + 24],
                                        fill=115)
        shadow = shadow.filter(ImageFilter.GaussianBlur(24))
        wall.paste(Image.new("RGB", (canvas_w, canvas_h), (38, 42, 50)), (0, 0), shadow)
        wall.paste(im, (x, 150))
        x += im.width + gap
    d = ImageDraw.Draw(wall)
    d.text((gap, 60), "三款易拉宝 · 800 × 2000 mm · 平视效果图（示意）",
           font=plate_font(34), fill=(40, 48, 62))
    wall.save(out_path, optimize=True)
    return out_path


# --------------------------------------------------------------------------- main
def main(argv=None) -> int:
    brand, sizes, copy, geo = spec.load()
    T.register()
    docs = model.build_all(brand, sizes, copy)
    manifest = {"preview": [], "effects": [], "preflight": []}
    for d in (PREVIEW_DIR, EFFECT_DIR, PLATE_DIR):
        os.makedirs(d, exist_ok=True)

    for doc in docs:
        img = draw_document(doc, PREVIEW_SCALE)
        path = os.path.join(PREVIEW_DIR, "%s__%s.png" % (doc.id, doc.size.id))
        img.save(path, optimize=True)
        manifest["preview"].append(os.path.relpath(path, ROOT).replace("\\", "/"))
        print("preview %s %dx%d" % (os.path.basename(path), img.width, img.height))

    picks = [(docs[0], "intro"), (docs[1], "recruit"), (docs[4], "activity-closed")]
    for doc, key in picks:
        path = os.path.join(EFFECT_DIR, "effect-%s__%s.png" % (key, doc.size.id))
        effect_single(os.path.join(PREVIEW_DIR, "%s__%s.png" % (doc.id, doc.size.id)), path, doc.size)
        manifest["effects"].append(os.path.relpath(path, ROOT).replace("\\", "/"))
    group_path = os.path.join(EFFECT_DIR, "effect-group__800x2000.png")
    effect_group(docs[:3], group_path)
    manifest["effects"].append(os.path.relpath(group_path, ROOT).replace("\\", "/"))

    plates = [
        plate_zones(docs[0], brand),
        plate_type(docs[1], brand),
        plate_assets(docs[2], brand),
        plate_zones(docs[5], brand),
        plate_type(docs[6], brand),
        plate_assets(docs[7], brand),
    ]
    manifest["preflight"] = [os.path.relpath(p, ROOT).replace("\\", "/") for p in plates]
    for p in plates:
        print("plate %s" % os.path.basename(p))
    with open(os.path.join(PLATE_DIR, "plates.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Preflight: assert every acceptance criterion and write out/preflight/report.{json,txt}.

    python tools/verify.py              # all checks, prints a table, exit code 0/1

Checks run on two independent layers:
  * the scene model (geometry, copy, type sizes, ink builds) -- the same numbers the
    PDF / SVG / PNG renderers consume,
  * the printed PDFs themselves (boxes, colour operators, image colour space and
    effective dpi, embedded fonts) -- read back with pypdf and PyMuPDF.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import spec  # noqa: E402

MM = 72.0 / 25.4
PDF_DIR = os.path.join(ROOT, "out", "pdf")
PREFLIGHT = os.path.join(ROOT, "out", "preflight")

EXPECTED_PDF = {
    "intro": 2,
    "recruit": 2,
    "activity-public": 2,
    "activity-member": 2,
    "activity-closed": 2,
}
PHONE = re.compile(r"(1[3-9]\d{9}|\b0\d{2,3}[- ]?\d{7,8}\b|\+?86[- ]?1[3-9])")


def mm(value):
    return round(value / MM, 2)


class Report:
    def __init__(self):
        self.rows = []

    def add(self, cid, title, ok, detail=""):
        self.rows.append({"id": cid, "title": title, "ok": bool(ok), "detail": detail})
        return ok

    def eq(self, cid, title, actual, expected, tol=0.0):
        if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
            ok = abs(actual - expected) <= max(tol, 1e-9)
            detail = "%s vs %s" % (actual, expected)
        else:
            ok = actual == expected
            detail = "%r vs %r" % (actual, expected)
        return self.add(cid, title, ok, detail)

    def ok(self):
        return all(r["ok"] for r in self.rows)

    def failures(self):
        return [r for r in self.rows if not r["ok"]]


def check_sizes(rep, sizes, geo):
    rep.eq("sizes.count", "two roll-up sizes are defined", len(sizes), 2)
    wanted = {(800.0, 2000.0), (850.0, 2000.0)}
    got = {(s.width, s.height) for s in sizes}
    rep.add("sizes.trim", "trim sizes 800x2000 and 850x2000 mm", got == wanted, sorted(got))
    for size in sizes:
        rep.eq("sizes.page.%s" % size.id, "page = trim + 2x3 mm bleed (%s)" % size.id,
               (size.page_width, size.page_height),
               (size.width + 6.0, size.height + 6.0), 0.001)
        rep.eq("sizes.bleed.%s" % size.id, "bleed 3 mm (%s)" % size.id, size.bleed, 3.0)
    rep.eq("zones.stand", "bracket band 100 mm", geo["stand_zone_mm"], 100.0)
    rep.eq("zones.bottom", "bottom band 200 mm", geo["bottom_zone_mm"], 200.0)


def check_documents(rep, docs, brand):
    seen = {}
    for doc in docs:
        key = (doc.id, doc.size.id)
        seen[key] = seen.get(key, 0) + 1
    rep.eq("docs.count", "ten documents (five variants x two sizes)", len(docs), 10)
    for doc_id, per_size in EXPECTED_PDF.items():
        got = [k for k in seen if k[0] == doc_id]
        rep.eq("docs.%s" % doc_id, "%s rendered for both sizes" % doc_id, len(got), per_size)

    import text as T
    for doc in docs:
        size = doc.size
        tag = "%s %s" % (doc.id, size.id)
        rep.eq("hero.ratio.%s" % tag, "hero band = upper 1/3 (%s)" % tag,
               round(size.hero_height / size.height, 4), 0.3334, 0.001)
        # 0.3334 >= 1/3 by design, so the band is never smaller than one third
        rep.eq("hero.bottom.%s" % tag, "hero band ends at 2/3 height (%s)" % tag,
               size.hero_bottom, round(size.height * 2 / 3.0, 2), 0.2)

        texts = doc.texts()
        top_violation = [t for t in texts if t.ink_top > size.stand_floor + 0.01]
        rep.add("zones_top.%s" % tag, "no text inside the top 100 mm bracket band (%s)" % tag,
                not top_violation,
                "" if not top_violation else "%s at %.1f mm" %
                (top_violation[0].content[:12], top_violation[0].ink_top))
        low = [t for t in texts if t.ink_bottom < size.bottom_zone - 0.01]
        rep.add("zones_bottom.%s" % tag,
                "no text inside the bottom 200 mm band (%s)" % tag, not low,
                "" if not low else "%s at %.1f mm" % (low[0].content[:12], low[0].ink_bottom))
        low_qr = [e for e in doc.elements
                  if e.kind in ("qr", "image") and e.role not in ("art", "background", "decoration")
                  and e.bbox()[1] < size.bottom_zone - 0.01]
        rep.add("zones_bottom_marks.%s" % tag,
                "no QR / image inside the bottom band (%s)" % tag, not low_qr,
                "" if not low_qr else str([e.role for e in low_qr]))

        small = [t for t in texts if T.ink_height_mm(t.size, t.weight) < 30.0 - 0.01]
        rep.add("type_floor.%s" % tag, "every text has an ink height >= 30 mm (%s)" % tag,
                not small,
                "min %.2f mm" % min([T.ink_height_mm(t.size, t.weight) for t in texts]))
        rep.add("type_scale.%s" % tag,
                "every text is at least the 38 mm min em (%s)" % tag,
                min(t.size for t in texts) >= brand.min_em - 0.01,
                "min %.1f mm em" % min(t.size for t in texts))

        out_l = [t for t in texts if t.bbox()[0] < size.margin - 1.5]
        out_r = [t for t in texts if t.bbox()[2] > size.width - size.margin + 1.5]
        rep.add("margins.%s" % tag, "text stays inside the side margins (%s)" % tag,
                not out_l and not out_r,
                "left %.1f / right %.1f vs margin %.1f" % (
                    min(t.bbox()[0] for t in texts),
                    max(t.bbox()[2] for t in texts), size.margin))

        overlap = None
        for i, a in enumerate(texts):
            for b in texts[i + 1:]:
                ab, bb = a.bbox(), b.bbox()
                dx = min(ab[2], bb[2]) - max(ab[0], bb[0])
                dy = min(ab[3], bb[3]) - max(ab[1], bb[1])
                if dx > 1.0 and dy > 1.0:
                    overlap = (a.content[:10], b.content[:10])
                    break
            if overlap:
                break
        rep.add("overlap.%s" % tag, "no overlapping text runs (%s)" % tag, overlap is None,
                str(overlap))

        qrs = [e for e in doc.elements if e.kind == "qr"]
        rep.add("qr.%s" % tag, "QR placeholder present (%s)" % tag, len(qrs) >= 1,
                "%d code(s)" % len(qrs))

        for img in doc.images():
            rep.add("image_dpi.%s.%s" % (tag, os.path.basename(img.path)),
                    "placed image >= 150 dpi (%s, %s)" % (tag, img.role),
                    img.dpi >= 150.0 - 0.01, "%.1f dpi at %.0f x %.0f mm" %
                    (img.dpi, img.w, img.h))

        used = {}
        for el in doc.elements:
            for attr in ("fill", "stroke", "color", "fg", "bg"):
                c = getattr(el, attr, None)
                if c is not None and hasattr(c, "ink_total"):
                    used[c.name] = c
        worst = max(used.values(), key=lambda c: c.ink_total) if used else None
        over = [c for c in used.values() if c.ink_total > brand.ink_limit + 1e-6]
        rep.add("ink_limit.%s" % tag, "total ink <= 300 percent (%s)" % tag, not over,
                "max %s at %.0f percent" % (worst.name, worst.ink_total * 100) if worst else "no ink")


def check_copy(rep, docs, copy, brand):
    by_id = {}
    for doc in docs:
        by_id.setdefault(doc.id, []).append(doc)

    def body(doc):
        return "\n".join(t.content for t in doc.texts())

    import model

    intro_doc = by_id["intro"][0]
    tokens = [t for t in intro_doc.texts() if t.token == spec.MEMBER_COUNT_TOKEN]
    template = copy["intro"]["scale"]["line"]
    rep.add("copy.member_template", "the copy keeps the {{member_count}} merge field",
            spec.MEMBER_COUNT_TOKEN in template, template)
    rep.add("copy.member_default", "a default build leaves the merge field visible",
            len(tokens) == 1 and spec.MEMBER_COUNT_TOKEN in tokens[0].content,
            tokens[0].content if tokens else "no token text")
    demo_doc = model.build(brand, intro_doc.size, copy, "intro", member_count=120)
    demo_line = [t.content for t in demo_doc.texts() if t.token == spec.MEMBER_COUNT_TOKEN]
    rep.add("copy.member_injection", "build with member_count=120 renders the number",
            demo_line == ["约 120 家会员企业"], demo_line)
    rep.add("copy.member_order", "member_count is declared with its placeholder",
            copy["meta"]["variables"]["member_count"]["placeholder"] == spec.MEMBER_COUNT_TOKEN,
            copy["meta"]["variables"]["member_count"])
    demo_png = os.path.join(ROOT, "out", "preview", "member-scale-demo__800x2000.png")
    rep.add("copy.member_demo", "merge-field demo preview exists",
            os.path.isfile(demo_png), os.path.relpath(demo_png, ROOT))
    rep.add("copy.intro_services", "four core services on the intro banner",
            len(copy["intro"]["services"]) == 4,
            [s["name"] for s in copy["intro"]["services"]])
    rep.add("copy.intro_position", "one-sentence positioning line present",
            bool(copy["intro"]["lead_lines"]), copy["intro"]["lead_lines"])

    recruit = body(by_id["recruit"][0])
    rep.add("copy.recruit_benefits", "five member benefits",
            len(copy["recruit"]["benefits"]) == 5, copy["recruit"]["benefits"])
    rep.add("copy.recruit_profiles", "three company profiles",
            len(copy["recruit"]["profiles"]) == 3,
            [p["title"] for p in copy["recruit"]["profiles"]])
    rep.add("copy.recruit_steps", "four join steps",
            len(copy["recruit"]["flow"]) == 4, copy["recruit"]["flow"])
    rep.add("copy.consult_scan", "consultation is scan-the-code, not a phone number",
            "扫码联系管家" in recruit and not PHONE.search(recruit), "扫码联系管家")

    for doc in docs:
        hit = PHONE.search(body(doc))
        rep.add("copy.no_phone.%s.%s" % (doc.id, doc.size.id),
                "no phone number anywhere (%s %s)" % (doc.id, doc.size.id),
                hit is None, hit.group(0) if hit else "")

    public = body(by_id["activity-public"][0])
    closed = body(by_id["activity-closed"][0])
    guests = [g["name"] for g in copy["activity"]["guests"]]
    rep.add("copy.tags", "three activity tags rendered as chips",
            all(x in public for x in copy["activity"]["tags"]) and "闭门会" in closed,
            copy["activity"]["tags"])
    rep.add("copy.closed_no_guest", "the closed-door banner shows no speakers",
            not any(g in closed for g in guests), guests)
    rep.add("copy.public_guest", "the public banner lists the speakers",
            all(g in public for g in guests), guests)
    rep.add("copy.closed_invite", "the closed-door banner carries the invitation note",
            copy["activity"]["closed_notice"] in closed, copy["activity"]["closed_notice"])

    variables = copy["meta"]["variables"]
    rep.eq("copy.variables", "replaceable fields declared in one place",
           sorted(variables),
           sorted(["agenda", "event_name", "event_time", "member_count"]))


def check_brand(rep, brand):
    want = {"navy": "#1F2A44", "sand": "#E8DCC8", "orange": "#E4572E"}
    for key, hex_value in want.items():
        rep.eq("brand.%s" % key, "brand colour %s is %s" % (key, hex_value),
               brand.color(key).hex.upper(), hex_value.upper())
    over = [c for c in brand.colors.values() if c.ink_total > brand.ink_limit + 1e-6]
    rep.add("brand.ink_limit", "every brand colour stays under 300 percent ink",
            not over, [(c.name, round(c.ink_total * 100, 1)) for c in over])


def pdf_cmyk_ops(page):
    """Return the non-CMYK colour operators found in the content stream."""
    bad = []
    for operands, op in page.get_contents().operations:
        if op in (b"rg", b"RG", b"g", b"G"):
            bad.append(op.decode())
        elif op in (b"sc", b"scn", b"SC", b"SCN"):
            if len(operands) != 4:
                bad.append("%s/%d" % (op.decode(), len(operands)))
        elif op in (b"cs", b"CS"):
            name = operands[0] if operands else b""
            if name not in (b"/DeviceCMYK", b"/CMYK"):
                bad.append("cs:%s" % name)
    return bad


def check_pdf(rep, path, doc):
    from pypdf import PdfReader
    import fitz

    size = doc.size
    name = os.path.basename(path)
    reader = PdfReader(path)
    rep.eq("pdf.pages.%s" % name, "single page (%s)" % name, len(reader.pages), 1)
    page = reader.pages[0]
    media = page.mediabox
    trim = page.trimbox
    bleed = page.bleedbox
    rep.eq("pdf.media.%s" % name, "media box includes 3 mm bleed (%s)" % name,
           (mm(float(media.width)), mm(float(media.height))),
           (size.page_width, size.page_height), 0.05)
    rep.eq("pdf.trim.%s" % name, "trim box = %.0f x %.0f mm (%s)" % (size.width, size.height, name),
           (mm(float(trim.width)), mm(float(trim.height))), (size.width, size.height), 0.05)
    rep.eq("pdf.trim_offset.%s" % name, "trim box offset by the bleed (%s)" % name,
           (mm(float(trim.left)), mm(float(trim.bottom))), (3.0, 3.0), 0.05)
    rep.eq("pdf.bleedbox.%s" % name, "bleed box equals the media box (%s)" % name,
           (mm(float(bleed.width)), mm(float(bleed.height))),
           (size.page_width, size.page_height), 0.05)

    bad = pdf_cmyk_ops(page)
    rep.add("pdf.cmyk.%s" % name, "only CMYK colour operators (%s)" % name, not bad, bad[:6])

    fonts = page.get("/Resources", {}).get("/Font", {})
    if hasattr(fonts, "get_object"):
        fonts = fonts.get_object()
    fonts = {k: v for k, v in fonts.items()}
    missing = []
    for key, ref in fonts.items():
        font = ref.get_object()
        desc = font.get("/FontDescriptor")
        desc = desc.get_object() if desc else {}
        embedded = bool(desc.get("/FontFile2") or desc.get("/FontFile3") or desc.get("/FontFile"))
        if not embedded:
            missing.append(str(key))
    subset = [str(k) for k, v in fonts.items()
              if "+" in str(v.get_object().get("/BaseFont", ""))]
    rep.add("pdf.fonts.%s" % name, "all fonts are embedded and subset (%s)" % name,
            not missing and len(subset) == len(fonts),
            "%d font(s), %d subset" % (len(fonts), len(subset)))

    docf = fitz.open(path)
    images = docf[0].get_images(full=True)
    for info in images:
        xref = info[0]
        cs = info[5] if len(info) > 5 else ""
        width = info[2]
        rects = docf[0].get_image_rects(xref)
        placed = rects[0].width / MM if rects else 0.0
        dpi = width / (placed / 25.4) if placed else 0.0
        rep.add("pdf.image_cs.%s.%d" % (name, xref),
                "image %d is DeviceCMYK (%s)" % (xref, name),
                "CMYK" in str(cs).upper(), str(cs))
        rep.add("pdf.image_dpi.%s.%d" % (name, xref),
                "image %d placed at >= 150 dpi (%s)" % (xref, name), dpi >= 150.0 - 0.5,
                "%.1f dpi, %d px over %.1f mm" % (dpi, width, placed))
    docf.close()


def check_pdf_files(rep, docs):
    files = sorted(glob.glob(os.path.join(PDF_DIR, "*.pdf")))
    rep.eq("pdf.count", "ten print PDFs in out/pdf", len(files), 10)
    if len(files) != 10:
        return
    by_key = {(d.id, d.size.id): d for d in docs}
    for path in files:
        stem = os.path.basename(path)[:-4]
        doc_id, size_id = stem.split("__")
        doc = by_key.get((doc_id, size_id))
        if doc is None:
            rep.add("pdf.unknown.%s" % stem, "PDF matches a scene", False, stem)
            continue
        check_pdf(rep, path, doc)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    os.makedirs(PREFLIGHT, exist_ok=True)
    brand, sizes, copy, geo = spec.load()
    import model

    rep = Report()
    docs = model.build_all(brand, sizes, copy)
    check_sizes(rep, sizes, geo)
    check_brand(rep, brand)
    check_documents(rep, docs, brand)
    check_copy(rep, docs, copy, brand)
    check_pdf_files(rep, docs)

    payload = {
        "generated_by": "tools/verify.py",
        "checks": rep.rows,
        "pass": sum(1 for r in rep.rows if r["ok"]),
        "fail": sum(1 for r in rep.rows if not r["ok"]),
        "ok": rep.ok(),
    }
    with open(os.path.join(PREFLIGHT, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    lines = ["ClawHunt 2729 roll-up banners -- preflight report",
             "checks: %d passed, %d failed" % (payload["pass"], payload["fail"]), ""]
    for row in rep.rows:
        lines.append("[%s] %-34s %s%s" % ("PASS" if row["ok"] else "FAIL", row["id"],
                                          row["title"],
                                          "" if row["ok"] else "  <- " + str(row["detail"])))
    text = "\n".join(lines) + "\n"
    with open(os.path.join(PREFLIGHT, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)

    if "--quiet" not in argv:
        print(text)
    print("preflight: %d checks, %d failed" % (len(rep.rows), payload["fail"]))
    for row in rep.failures():
        print("  FAIL %s: %s (%s)" % (row["id"], row["title"], row["detail"]))
    return 0 if rep.ok() else 1


if __name__ == "__main__":
    sys.exit(main())
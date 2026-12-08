"""Acceptance tests: the checks a reviewer can run without opening a PDF viewer.

    python -m unittest discover -s tests -v

The tests re-derive everything from content/*.json through tools/model.py, so
they fail if a later copy edit breaks a placement rule (the same rules that
tools/verify.py asserts on the finished PDFs).
"""

from __future__ import annotations

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import model  # noqa: E402
import spec  # noqa: E402
import text as T  # noqa: E402

PHONE = re.compile(r"(1[3-9]\d{9}|\b0\d{2,3}[- ]?\d{7,8}\b)")


class Deliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.brand, cls.sizes, cls.copy, cls.geo = spec.load()
        cls.docs = model.build_all(cls.brand, cls.sizes, cls.copy)

    def doc(self, doc_id, size_id):
        for d in self.docs:
            if d.id == doc_id and d.size.id == size_id:
                return d
        raise AssertionError("missing document %s %s" % (doc_id, size_id))

    def test_ten_documents_and_two_sizes(self):
        self.assertEqual(len(self.docs), 10)
        self.assertEqual(sorted({(s.width, s.height) for s in self.sizes}),
                         [(800.0, 2000.0), (850.0, 2000.0)])
        for size in self.sizes:
            self.assertEqual(size.page_width, size.width + 2 * size.bleed)
            self.assertEqual(size.page_height, size.height + 2 * size.bleed)
            self.assertEqual(size.bleed, 3.0)

    def test_hero_band_is_the_upper_third(self):
        for doc in self.docs:
            size = doc.size
            self.assertGreaterEqual(size.hero_height, size.height / 3 - 0.1)
            self.assertAlmostEqual(size.hero_bottom, size.height * 2 / 3, delta=0.2)

    def test_keep_clear_bands(self):
        for doc in self.docs:
            size = doc.size
            for t in doc.texts():
                self.assertLessEqual(t.ink_top, size.stand_floor + 0.01,
                                     "%s in the bracket band" % t.content[:12])
                self.assertGreaterEqual(t.ink_bottom, size.bottom_zone - 0.01,
                                        "%s in the bottom band" % t.content[:12])

    def test_type_is_readable_from_two_metres(self):
        for doc in self.docs:
            for t in doc.texts():
                self.assertGreaterEqual(T.ink_height_mm(t.size, t.weight), 30.0 - 0.01,
                                        "%s too small" % t.content[:12])
                self.assertGreaterEqual(t.size, self.brand.min_em - 0.01)

    def test_text_stays_in_the_margins_and_never_overlaps(self):
        for doc in self.docs:
            size = doc.size
            texts = doc.texts()
            for t in texts:
                self.assertGreaterEqual(t.bbox()[0], size.margin - 1.5, t.content[:12])
                self.assertLessEqual(t.bbox()[2], size.width - size.margin + 1.5, t.content[:12])
            for i, a in enumerate(texts):
                for b in texts[i + 1:]:
                    ab, bb = a.bbox(), b.bbox()
                    dx = min(ab[2], bb[2]) - max(ab[0], bb[0])
                    dy = min(ab[3], bb[3]) - max(ab[1], bb[1])
                    self.assertFalse(dx > 1.0 and dy > 1.0,
                                     "%r overlaps %r" % (a.content[:10], b.content[:10]))

    def test_member_count_is_a_build_time_variable(self):
        # 1. the copy holds a merge field, not a number
        template = self.copy["intro"]["scale"]["line"]
        self.assertEqual(template, "约 {{member_count}} 家会员企业")
        self.assertEqual(self.copy["meta"]["variables"]["member_count"]["placeholder"],
                         "{{member_count}}")
        # 2. a default build keeps the field visible (template hand-off)
        intro = self.doc("intro", "800x2000")
        default_line = [t.content for t in intro.texts()
                        if t.token == "{{member_count}}"]
        self.assertEqual(default_line, ["约 {{member_count}} 家会员企业"])
        # 3. supplying a value substitutes it, and the line still fits the strip
        for size in self.sizes:
            doc = model.build(self.brand, size, self.copy, "intro", member_count=120)
            line = [t for t in doc.texts() if t.token == "{{member_count}}"][0]
            self.assertEqual(line.content, "约 120 家会员企业")
            self.assertLessEqual(line.width, size.content_width - 64 + 0.01)
            self.assertGreaterEqual(T.ink_height_mm(line.size, line.weight), 30.0)
        # 4. the literal "N" placeholder is still renderable for legacy layouts
        legacy = model.build(self.brand, self.sizes[0], self.copy, "intro", member_count="N")
        self.assertIn("约 N 家会员企业",
                      [t.content for t in legacy.texts()])

    def test_no_phone_numbers_and_consult_is_a_qr(self):
        for doc in self.docs:
            body = "\n".join(t.content for t in doc.texts())
            self.assertIsNone(PHONE.search(body), doc.id)
            self.assertTrue([e for e in doc.elements if e.kind == "qr"], doc.id)
        recruit = "\n".join(t.content for t in self.doc("recruit", "800x2000").texts())
        self.assertIn("扫码联系管家", recruit)

    def test_activity_tags_and_closed_door(self):
        guests = [g["name"] for g in self.copy["activity"]["guests"]]
        closed = "\n".join(t.content for t in self.doc("activity-closed", "800x2000").texts())
        public = "\n".join(t.content for t in self.doc("activity-public", "800x2000").texts())
        for name in guests:
            self.assertNotIn(name, closed)
            self.assertIn(name, public)
        self.assertIn(self.copy["activity"]["closed_notice"], closed)

    def test_ink_limit_and_brand_colours(self):
        want = {"navy": "#1F2A44", "sand": "#E8DCC8", "orange": "#E4572E"}
        for key, value in want.items():
            self.assertEqual(self.brand.color(key).hex.upper(), value)
        for color in self.brand.colors.values():
            self.assertLessEqual(color.ink_total, self.brand.ink_limit + 1e-6, color.name)

    def test_images_are_print_resolution(self):
        for doc in self.docs:
            for img in doc.images():
                self.assertGreaterEqual(img.dpi, 150.0, img.path)


class PrintedFiles(unittest.TestCase):
    """Optional: the checks that need the rendered PDFs (skipped before a build)."""

    PDF_DIR = os.path.join(ROOT, "out", "pdf")

    @classmethod
    def setUpClass(cls):
        if not os.path.isdir(cls.PDF_DIR) or len(os.listdir(cls.PDF_DIR)) < 10:
            raise unittest.SkipTest("run python tools/build.py first")
        from pypdf import PdfReader
        cls.reader = PdfReader

    def test_ten_pdfs_with_trim_and_bleed_boxes(self):
        brand, sizes, copy, geo = spec.load()
        by_id = {s.id: s for s in sizes}
        files = sorted(f for f in os.listdir(self.PDF_DIR) if f.endswith(".pdf"))
        self.assertEqual(len(files), 10)
        for name in files:
            doc_id, size_id = name[:-4].split("__")
            size = by_id[size_id]
            page = self.reader(os.path.join(self.PDF_DIR, name)).pages[0]
            def mm(v):
                return round(float(v) / (72.0 / 25.4), 2)
            self.assertAlmostEqual(mm(page.mediabox.width), size.page_width, delta=0.05)
            self.assertAlmostEqual(mm(page.trimbox.width), size.width, delta=0.05)
            self.assertAlmostEqual(mm(page.trimbox.left), 3.0, delta=0.05)
            self.assertAlmostEqual(mm(page.bleedbox.width), size.page_width, delta=0.05)

    def test_pdfs_use_cmyk_only(self):
        for name in sorted(os.listdir(self.PDF_DIR)):
            if not name.endswith(".pdf"):
                continue
            page = self.reader(os.path.join(self.PDF_DIR, name)).pages[0]
            for operands, op in page.get_contents().operations:
                self.assertNotIn(op, (b"rg", b"RG", b"g", b"G"), name)
                if op in (b"sc", b"scn", b"SC", b"SCN"):
                    self.assertEqual(len(operands), 4, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)

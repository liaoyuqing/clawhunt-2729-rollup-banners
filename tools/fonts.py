"""Font preparation: build static, subset Noto Sans SC faces for print + source files.

The banner system ships three weights (Regular/Medium/Bold) derived from the
upstream variable font "Noto Sans SC" (SIL Open Font License 1.1).  The
variable font is instanced to a static weight and subset to the characters that
the artwork actually uses (plus ASCII and the CJK punctuation block) so the
repository stays small and every PDF embeds exactly one compact subset.

Run:  python tools/fonts.py            (cached; no-op when files exist)
      python tools/fonts.py --force
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont as FTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT_DIR = os.path.join(ROOT, "assets", "fonts")

# Local variable font used as the single upstream source (OFL 1.1).
SOURCE_VF_CANDIDATES = [
    r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
    os.path.join(FONT_DIR, "NotoSansSC-VF.ttf"),
]

FACES = [
    # (file stem, weight axis value, postscript-ish name used by reportlab)
    ("NotoSansSC-Regular", 400, "NotoSansSC"),
    ("NotoSansSC-Medium", 500, "NotoSansSC-Medium"),
    ("NotoSansSC-Bold", 700, "NotoSansSC-Bold"),
]

# Characters always kept so that the shipped fonts stay usable for light editing
# of the Chinese copy: ASCII, CJK punctuation, full-width forms, currency.
ALWAYS = (
    "".join(chr(c) for c in range(0x20, 0x7F))
    + "　、。，．·：；！？（）【】《》「」『』…—－～·０１２３４５６７８９"
    + "×÷±≤≥％‰°①②③④⑤⑥⑦⑧⑨⑩"
    # reference hanzi used by the "character height" metric in tools/text.py
    + "国会员平台权益加空让永昌"
)


def find_source_vf() -> str:
    for candidate in SOURCE_VF_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate
    raise SystemExit(
        "Noto Sans SC variable font not found. Place NotoSansSC-VF.ttf in "
        "assets/fonts/ (download: https://fonts.google.com/noto/specimen/Noto+Sans+SC)."
    )


def collect_text(extra: str = "") -> str:
    """Union of the characters used by content/*.json, tools/*.py and a safe set.

    The tool sources are scanned too: a CJK literal that lives in code (a section
    caption, an annotation) must be in the subset or it would silently render as
    .notdef in print.
    """
    chars = set(ALWAYS) | set(extra)
    dirs = [os.path.join(ROOT, "content"), os.path.join(ROOT, "tools")]
    for directory in dirs:
        for name in sorted(os.listdir(directory)):
            if not name.endswith((".json", ".py")):
                continue
            with open(os.path.join(directory, name), "r", encoding="utf-8") as fh:
                raw = fh.read()
            chars |= {ch for ch in raw if 0x3000 <= ord(ch) or 0x20 <= ord(ch) < 0x7F}
    return "".join(sorted(chars))


def build_face(vf_path: str, stem: str, weight: int, ps_name: str, text: str, force: bool) -> str:
    out_path = os.path.join(FONT_DIR, stem + ".ttf")
    vf = FTFont(vf_path)
    static = instantiateVariableFont(vf, {"wght": weight}, inplace=False, updateFontNames=True)
    # Trim to the used glyph set; keep GDEF/GPOS so kerning of latin pairs survives.
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.recalc_bounds = True
    opts.drop_tables += ["DSIG"]
    tmp_path = out_path + ".tmp.ttf"
    static.save(tmp_path)

    font = subset.load_font(tmp_path, opts)
    subsetter = subset.Subsetter(options=opts)
    subsetter.populate(text=text)
    subsetter.subset(font)
    subset.save_font(font, out_path, opts)
    print("wrote   %s  (%d bytes)" % (os.path.relpath(out_path, ROOT), os.path.getsize(out_path)))
    return out_path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="rebuild even when cached")
    args = parser.parse_args(argv)

    os.makedirs(FONT_DIR, exist_ok=True)
    text = collect_text()
    print("glyph source text: %d chars" % len(text))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    manifest_path = os.path.join(FONT_DIR, "manifest.json")
    cached = None
    if os.path.isfile(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as fh:
            cached = json.load(fh)
    all_present = cached and all(
        os.path.isfile(os.path.join(FONT_DIR, f["file"])) for f in cached.get("faces", [])
    )
    if cached and cached.get("text_sha256") == digest and all_present and not args.force:
        print("fonts up to date (%s)" % digest)
        return 0
    # Only a rebuild needs the upstream variable font: the shippable subset files
    # are in assets/fonts/, so a clean clone can rebuild without downloading it.
    vf_path = find_source_vf()
    built = []
    for stem, weight, ps_name in FACES:
        built.append(build_face(vf_path, stem, weight, ps_name, text, args.force))
    gc.collect()
    for stem, _, _ in FACES:
        tmp_path = os.path.join(FONT_DIR, stem + ".ttf.tmp.ttf")
        if os.path.isfile(tmp_path):
            os.remove(tmp_path)
    manifest = {
        "upstream": os.path.basename(vf_path),
        "license": "SIL Open Font License 1.1",
        "license_file": "OFL.txt",
        "text_sha256": digest,
        "faces": [
            {"file": os.path.basename(p), "weight": w, "family": "Noto Sans SC"}
            for p, (_, w, _) in zip(built, FACES)
        ],
        "subset_glyph_budget": len(text),
    }
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())

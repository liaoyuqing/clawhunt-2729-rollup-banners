"""One-command build: fonts, art, print PDFs, SVG sources, previews, checks.

    python tools/build.py                          # merge field stays visible
    python tools/build.py --member-count 120       # inject 120 into the copy
    python tools/build.py --member-count N         # literal N placeholder
    python tools/build.py --quick                  # skip the 200 dpi art and previews

--member-count fills the {{member_count}} merge field in content/copy.json
(«约 {{member_count}} 家会员企业»).  Without it the artwork keeps the field
visible, which is what a template hand-off needs; with a value the same scene is
rendered with the number.  Either way a demo preview is written to
out/preview/member-scale-demo__800x2000.png so the substitution is demonstrable.

The font step is cached on a hash of the copy files, so editing content/copy.json
and re-running the build re-subsets the fonts when new characters appear.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fonts  # noqa: E402
import spec  # noqa: E402

DEMO_MEMBER_COUNT = 120
DEMO_PREVIEW = os.path.join(ROOT, "out", "preview", "member-scale-demo__800x2000.png")


def render_member_demo() -> str:
    """Render the intro banner once with a real number (proof of injection)."""
    import model
    import raster

    brand, sizes, copy, _geo = spec.load()
    doc = model.build(brand, sizes[0], copy, "intro", member_count=DEMO_MEMBER_COUNT)
    os.makedirs(os.path.dirname(DEMO_PREVIEW), exist_ok=True)
    raster.draw_document(doc, raster.PREVIEW_SCALE).save(DEMO_PREVIEW, optimize=True)
    print("demo    %s  (member_count=%d)" %
          (os.path.relpath(DEMO_PREVIEW, ROOT), DEMO_MEMBER_COUNT))
    return DEMO_PREVIEW


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="skip raster art and previews")
    parser.add_argument("--member-count", default=None, metavar="<int|N>",
                        help="fill {{member_count}}; omit to keep the merge field visible")
    args = parser.parse_args(argv)

    spec.set_member_count(spec.parse_member_count(args.member_count))
    resolved = spec.MEMBER_COUNT_OVERRIDE
    print("member_count: %s" % (resolved if resolved is not None else "{{member_count}} (merge field)"))

    t0 = time.time()
    print("== fonts ==")
    fonts.main([])

    if not args.quick:
        print("== art (200 dpi CMYK tonal field) ==")
        import genart
        genart.main()

    print("== print PDFs ==")
    import render_pdf
    render_pdf.main()

    print("== SVG sources ==")
    import render_svg
    render_svg.main()

    if not args.quick:
        print("== PNG previews, effects, preflight plates ==")
        import raster
        raster.main()

    print("== merge-field demo ==")
    render_member_demo()

    print("== preflight assertions ==")
    import verify
    code = verify.main([])

    print("\nbuild finished in %.1f s" % (time.time() - t0))
    return code


if __name__ == "__main__":
    sys.exit(main())
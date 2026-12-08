"""One-command build: fonts, art, print PDFs, SVG sources, previews, checks.

    python tools/build.py            # everything
    python tools/build.py --quick    # skip the 200 dpi raster and the previews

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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="skip raster art and previews")
    args = parser.parse_args(argv)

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

    print("== preflight assertions ==")
    import verify
    code = verify.main([])

    print("\nbuild finished in %.1f s" % (time.time() - t0))
    return code


if __name__ == "__main__":
    sys.exit(main())

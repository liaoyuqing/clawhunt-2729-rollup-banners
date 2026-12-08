"""Generate the hero tonal field raster (print CMYK + screen sRGB twin)."""

from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import art  # noqa: E402
import spec  # noqa: E402

ART_DIR = os.path.join(ROOT, "art")


def main(argv=None) -> int:
    brand, sizes, _, geo = spec.load()
    dpi = float(geo["raster"]["hero_dpi"])
    quality = int(geo["raster"].get("hero_jpeg_quality", 88))
    meta = {"quality": quality}
    for size in sizes:
        calm = (size.margin - 12, size.hero_bottom + 30,
                size.margin + size.content_width * 0.74, size.stand_floor - 8)
        cmyk, rgb, info = art.field(size, brand, dpi=dpi, calm=calm)
        stem = "hero-field-" + size.id
        cmyk_path = os.path.join(ART_DIR, stem + "-print.jpg")
        rgb_path = os.path.join(ART_DIR, stem + "-screen.jpg")
        cmyk_size, rgb_size = art.write(cmyk, rgb, cmyk_path, rgb_path, quality=quality)
        # one raster per banner size, but the field is size independent: keep the
        # primary size and reuse it for the wide adaptation (same page height).
        meta[size.id] = {
            "print_jpg": os.path.relpath(cmyk_path, ROOT).replace("\\", "/"),
            "screen_jpg": os.path.relpath(rgb_path, ROOT).replace("\\", "/"),
            "print_bytes": cmyk_size, "screen_bytes": rgb_size,
            "colour": "DeviceCMYK (4 channels, no ICC profile embedded)",
            "detail": info,
        }
        print("%s: %s px @ %.0f dpi, %.1f x %.1f mm, ink<=300%%: %s"
              % (size.id, info["px"], dpi, info["size_mm"][0], info["size_mm"][1],
                 info["ink_limit_ok"]))
    with open(os.path.join(ART_DIR, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"dpi": dpi, "quality": quality, "files": meta, "generator": "tools/genart.py"},
                  fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())

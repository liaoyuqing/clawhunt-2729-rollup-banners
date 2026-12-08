"""Procedural tonal field for the hero band (CMYK, print resolution).

Only the *tonal* layer is raster: a vertical navy gradient, a soft warm glow,
a dot field and a whisper of grain, all computed directly in ink space so the
300 % ink limit can never be violated by the blend.  The geometric motifs
(rings / ribbon / columns) are drawn as vectors by tools/model.py, which keeps
every edge crisp at any output resolution.

Why raster at all: a real, continuous-tone CMYK image is what print shops
expect for a "主视觉", and it makes the "images >= 150 dpi at final size" rule
meaningful instead of decorative.  The field is rendered at 200 dpi.
"""

from __future__ import annotations

import os

import numpy as np
from PIL import Image

MM_PER_INCH = 25.4


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _ink(color) -> np.ndarray:
    return np.array(color.cmyk, dtype=np.float32)


def _blend(img, target, alpha):
    a = np.clip(alpha, 0.0, 1.0).astype(np.float32)
    for i in range(4):
        img[..., i] += (target[i] - img[..., i]) * a


def field(size, brand, dpi=200.0, top_mm=None, bottom_mm=None, fade_mm=150.0,
          calm=None, seed=2729):
    """Render the tonal field for the hero band.

    Returns (cmyk uint8 HxWx4, rgb uint8 HxWx3, meta).
    """
    page_w = size.page_width
    top_mm = size.stand_floor if top_mm is None else top_mm
    hero_top = size.height + size.bleed
    bottom_mm = (size.hero_bottom - fade_mm) if bottom_mm is None else bottom_mm
    art_h = top_mm - bottom_mm

    scale = dpi / MM_PER_INCH
    w_px = int(round(page_w * scale))
    h_px = int(round(art_h * scale))
    x = (np.arange(w_px, dtype=np.float32) + 0.5) / scale
    y = top_mm - (np.arange(h_px, dtype=np.float32) + 0.5) / scale
    X, Y = np.meshgrid(x, y)

    navy_deep = _ink(brand.color("navy-deep"))
    navy = _ink(brand.color("navy"))
    sand = _ink(brand.color("sand"))

    # 1. vertical field
    t = np.clip((Y - bottom_mm) / art_h, 0.0, 1.0)
    img = np.empty((h_px, w_px, 4), dtype=np.float32)
    for i in range(4):
        img[..., i] = navy_deep[i] + (navy[i] - navy_deep[i]) * (t ** 1.25) * 0.85

    # 2. warm light from the upper right
    gx, gy = page_w * 0.86, top_mm - art_h * 0.22
    d = np.sqrt((X - gx) ** 2 + (Y - gy) ** 2) / (page_w * 0.85)
    _blend(img, sand, 0.16 * np.exp(-(d ** 2) * 2.0))

    # 3. dot field: a quiet texture that only lives on the right half
    step = 26.0
    gx0 = (X % step) - step * 0.5
    gy0 = (Y % step) - step * 0.5
    dots = 1.0 - _smoothstep(1.5, 2.8, np.sqrt(gx0 ** 2 + gy0 ** 2))
    fade_side = _smoothstep(0.30, 1.02, X / page_w)
    fade_vert = _smoothstep(bottom_mm + 30, bottom_mm + 260, Y)
    _blend(img, sand, dots * fade_side * fade_vert * 0.34)

    # 4. calm scrim so 2 m legibility never depends on where the glow lands
    if calm:
        x0, y0, x1, y1 = calm
        fx = 1.0 - _smoothstep(x1 - 40.0, x1 + 150.0, X)
        fy = _smoothstep(y0 - 120.0, y0 + 20.0, Y) * (1.0 - _smoothstep(y1 - 20.0, y1 + 140.0, Y))
        _blend(img, navy_deep, fx * fy * 0.70)

    # 5. fade out below the band so the field meets the flat ink seamlessly
    tail = _smoothstep(bottom_mm, bottom_mm + fade_mm * 0.85, Y)
    _blend(img, navy_deep, (1.0 - tail) ** 1.5)

    # 6. grain: keeps the CMYK gradient from banding on press
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 0.005, size=(h_px, w_px)).astype(np.float32)
    for i in range(4):
        img[..., i] += noise

    img = np.clip(img, 0.0, 1.0)
    cmyk = (img * 255.0 + 0.5).astype(np.uint8)
    c = img[..., 0]
    m = img[..., 1]
    yy = img[..., 2]
    k = img[..., 3]
    rgb = np.stack([(1.0 - c) * (1.0 - k), (1.0 - m) * (1.0 - k), (1.0 - yy) * (1.0 - k)], axis=-1)
    rgb8 = (np.clip(rgb, 0, 1) * 255.0 + 0.5).astype(np.uint8)
    meta = {
        "dpi": dpi,
        "px": [int(w_px), int(h_px)],
        "size_mm": [round(page_w, 2), round(art_h, 2)],
        "top_mm": round(top_mm, 2),
        "bottom_mm": round(bottom_mm, 2),
        "ink_limit_ok": bool(float(np.max(img.sum(axis=-1))) <= 3.0001),
        "mean_ink": [round(float(img[..., i].mean()), 4) for i in range(4)],
    }
    return cmyk, rgb8, meta


def write(cmyk, rgb8, cmyk_path, rgb_path, quality=92):
    os.makedirs(os.path.dirname(cmyk_path), exist_ok=True)
    Image.fromarray(cmyk, mode="CMYK").save(cmyk_path, format="JPEG", quality=quality, subsampling=0)
    Image.fromarray(rgb8, mode="RGB").save(rgb_path, format="JPEG", quality=quality)
    return os.path.getsize(cmyk_path), os.path.getsize(rgb_path)

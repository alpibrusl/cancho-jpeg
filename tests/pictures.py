#!/usr/bin/env python3
"""The test pictures: generated here, every time, from numbers. No camera's picture is one of them, or ever will be.

    python3 tests/pictures.py <directory>     writes them, for a person to look at; the judge makes its own in memory

Each is a synthetic pattern (a gradient, noise, stripes one pixel wide, blocks like text, flat colour, the corners of
the colour cube) at a size, encoded by Pillow at a quality, as grey or as colour at 4:4:4, 4:2:2 or 4:2:0, with or
without restart intervals, with libjpeg's standard Huffman tables or tables made for the picture (`optimize`). The
same call gives the same bytes.
"""
import io
import sys

import numpy as np
from PIL import Image

PATTERNS = ["gradient", "noise", "stripes", "blocks", "flat", "corners", "soft"]
SIZES = [(1, 1), (2, 2), (3, 5), (5, 3), (7, 7), (8, 8), (9, 9), (15, 17), (16, 16), (17, 15), (31, 33), (33, 17), (64, 48), (100, 75), (320, 240)]
MODES = ["grey", "4:4:4", "4:2:2", "4:2:0"]
QUALITIES = [30, 50, 75, 90, 95]


def pattern(name, w, h, seed):
    """An h x w x 3 array of bytes."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    if name == "gradient":
        a = np.stack([x * 255 // max(w - 1, 1), y * 255 // max(h - 1, 1), (x + y) * 255 // max(w + h - 2, 1)], -1)
    elif name == "noise":
        a = rng.integers(0, 256, (h, w, 3))
    elif name == "stripes":
        a = np.stack([(x % 2) * 255, (y % 2) * 255, ((x // 3 + y) % 2) * 255], -1)
    elif name == "blocks":
        a = np.full((h, w, 3), 255)
        for _ in range(max(4, w * h // 40)):
            x0, y0 = int(rng.integers(0, w)), int(rng.integers(0, h))
            a[y0:y0 + int(rng.integers(1, 6)), x0:x0 + int(rng.integers(1, 9))] = rng.integers(0, 60, 3)
    elif name == "flat":
        a = np.zeros((h, w, 3), int) + rng.integers(0, 256, 3)
    elif name == "corners":
        a = np.stack([((x * 4 // max(w, 1)) % 2) * 255, ((y * 4 // max(h, 1)) % 2) * 255, (((x + y) * 3 // max(w + h, 1)) % 2) * 255], -1)
    else:
        a = np.stack([127 + 120 * np.sin(x / 5.0 + seed), 127 + 120 * np.cos(y / 7.0), 127 + 100 * np.sin((x + y) / 11.0)], -1) + rng.integers(-6, 7, (h, w, 3))
    return np.clip(a, 0, 255).astype(np.uint8)


def encode(name, w, h, mode, quality, seed, restart=0, optimize=False, **more):
    a = pattern(name, w, h, seed)
    im = Image.fromarray(a)
    args = dict(quality=quality, optimize=optimize, **more)
    if mode == "grey":
        im = im.convert("L")
    else:
        args["subsampling"] = mode
    if restart:
        args["restart_marker_blocks"] = restart
    out = io.BytesIO()
    im.save(out, "JPEG", **args)
    return out.getvalue()


def pictures():
    """(name, bytes, what it is): every size in every mode once, then patterns, qualities, restarts and tables drawn."""
    made = []
    seed = 0
    for w, h in SIZES:
        for mode in MODES:
            seed += 1
            made.append(("%dx%d %s q75 %s" % (w, h, mode, PATTERNS[seed % len(PATTERNS)]), encode(PATTERNS[seed % len(PATTERNS)], w, h, mode, 75, seed), dict(mode=mode, restart=0, optimize=False)))
    rng = np.random.default_rng(2026)
    for name in PATTERNS:
        for mode in MODES:
            for quality in QUALITIES:
                seed += 1
                w, h = SIZES[int(rng.integers(4, len(SIZES) - 1))]
                restart = [0, 0, 1, 3, 8][int(rng.integers(0, 5))]
                optimize = bool(rng.integers(0, 2))
                made.append(("%dx%d %s q%d %s%s%s" % (w, h, mode, quality, name, " restart %d" % restart if restart else "", " own tables" if optimize else ""),
                             encode(name, w, h, mode, quality, seed, restart, optimize), dict(mode=mode, restart=restart, optimize=optimize)))
    for mode in MODES:
        for restart in (1, 2, 5, 40):
            seed += 1
            made.append(("320x240 %s q85 soft restart %d" % (mode, restart), encode("soft", 320, 240, mode, 85, seed, restart), dict(mode=mode, restart=restart, optimize=False)))
    return made


if __name__ == "__main__":
    for i, (name, data, _) in enumerate(pictures()):
        open("%s/%03d %s.jpg" % (sys.argv[1], i, name.replace(":", "")), "wb").write(data)

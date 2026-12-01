#!/usr/bin/env python3
"""Cutest Cat Picture Showdown - Make Fun entry (walta-exchange).

Draws a 1024x1024 picture of Miso, a ginger tabby kitten, face
close-up with big round eyes, pink nose, whiskers and a ball of red
yarn, on a warm cream background with little pink hearts.

Hand-rolled RGB canvas and PNG encoder (zlib + struct, standard
library only). Deterministic: same bytes on every run.

Output: <MAKEFUN_OUTPUT_DIR or /output>/entry.png
"""

import os
import struct
import zlib

W, H = 1024, 1024

CREAM_TOP = (255, 244, 220)
CREAM_BOT = (255, 226, 190)
ORANGE = (243, 166, 84)
ORANGE_DARK = (214, 128, 48)
CREAM_FUR = (255, 224, 178)
PINK = (244, 130, 150)
PINK_SOFT = (250, 180, 190)
DARK = (52, 38, 26)
WHITE = (255, 255, 255)
RED_YARN = (219, 84, 92)


class Canvas:
    """RGB canvas backed by one bytearray, with row-slice shape fills."""

    def __init__(self, w, h, top, bottom):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for y in range(h):
            t = y / (h - 1)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.px[y * w * 3:(y + 1) * w * 3] = bytes(c) * w

    def _row(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        base = (y * self.w + x0) * 3
        self.px[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def disc(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self._row(cy + dy, cx - dx, cx + dx + 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for dy in range(-ry, ry + 1):
            q = 1.0 - (dy / ry) ** 2
            dx = int(rx * (q ** 0.5)) if q > 0 else 0
            self._row(cy + dy, cx - dx, cx + dx + 1, color)

    def rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            self._row(yy, x, x + w, color)

    def tri(self, ax, ay, bx, by, cx, cy, color):
        pts = sorted([(ax, ay), (bx, by), (cx, cy)], key=lambda p: p[1])
        (x0, y0), (x1, y1), (x2, y2) = pts

        def edge(xa, ya, xb, yb, y):
            if yb == ya:
                return float(xa)
            return xa + (xb - xa) * (y - ya) / (yb - ya)

        for y in range(max(0, y0), min(self.h, y2 + 1)):
            if y < y1:
                xa = edge(x0, y0, x2, y2, y)
                xb = edge(x0, y0, x1, y1, y)
            else:
                xa = edge(x0, y0, x2, y2, y)
                xb = edge(x1, y1, x2, y2, y)
            self._row(y, int(min(xa, xb)), int(max(xa, xb)) + 1, color)

    def line(self, x0, y0, x1, y1, color, thick=3):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            t = i / steps
            self.disc(round(x0 + (x1 - x0) * t),
                      round(y0 + (y1 - y0) * t), thick, color)

    def heart(self, cx, cy, s, color):
        self.disc(cx - s // 2, cy - s // 3, s // 2, color)
        self.disc(cx + s // 2, cy - s // 3, s // 2, color)
        self.tri(cx - s, cy - s // 4, cx + s, cy - s // 4,
                 cx, cy + s, color)


def draw():
    cv = Canvas(W, H, CREAM_TOP, CREAM_BOT)
    # Little hearts in the corners.
    cv.heart(120, 130, 42, PINK_SOFT)
    cv.heart(904, 120, 36, PINK_SOFT)
    cv.heart(880, 900, 40, PINK_SOFT)
    # Ears, then head, so the head overlaps the ear bases.
    cv.tri(240, 420, 330, 190, 430, 380, ORANGE)
    cv.tri(594, 380, 694, 190, 784, 420, ORANGE)
    cv.tri(285, 380, 335, 245, 395, 360, PINK)
    cv.tri(629, 360, 689, 245, 739, 380, PINK)
    cv.disc(512, 570, 330, ORANGE)
    # Forehead stripes.
    cv.tri(440, 300, 470, 250, 500, 300, ORANGE_DARK)
    cv.tri(512, 290, 540, 245, 568, 292, ORANGE_DARK)
    cv.tri(585, 305, 610, 262, 632, 312, ORANGE_DARK)
    # Cream cheeks and chin.
    cv.ellipse(420, 700, 130, 80, CREAM_FUR)
    cv.ellipse(604, 700, 130, 80, CREAM_FUR)
    cv.ellipse(512, 760, 110, 70, CREAM_FUR)
    # Blush.
    cv.disc(330, 660, 30, PINK_SOFT)
    cv.disc(694, 660, 30, PINK_SOFT)
    # Big round eyes.
    for ex in (400, 624):
        cv.disc(ex, 520, 64, WHITE)
        cv.disc(ex, 525, 32, DARK)
        cv.disc(ex - 12, 505, 12, WHITE)
    # Pink triangle nose.
    cv.tri(478, 632, 546, 632, 512, 668, PINK)
    # Mouth: two short strokes down from the nose.
    cv.line(512, 668, 480, 700, DARK, 4)
    cv.line(512, 668, 544, 700, DARK, 4)
    # Whiskers.
    for y0, y1 in ((600, 570), (630, 620), (660, 670)):
        cv.line(200, y0, 330, y1, DARK, 3)
        cv.line(824, y0, 694, y1, DARK, 3)
    # Ball of red yarn, bottom right, with a loose string.
    cv.disc(838, 884, 72, RED_YARN)
    cv.line(838, 820, 900, 884, (170, 50, 55), 4)
    cv.line(780, 850, 890, 920, (170, 50, 55), 4)
    cv.line(770, 900, 830, 830, (170, 50, 55), 4)
    cv.line(770, 884, 660, 800, (170, 50, 55), 4)
    return cv


def chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(cv):
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    return png


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    data = encode_png(draw())
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), W, H))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

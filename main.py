#!/usr/bin/env python3
"""Cutest Cat Picture Showdown -- Make Fun entry (walta-exchange).

Renders Miso, a ginger tabby kitten in close-up: big round eyes,
pink nose, whiskers, a ball of red yarn, on a warm cream backdrop
sprinkled with little pink hearts.

Rewritten from scratch as a declarative scene: every picture element
is a plain data tuple in SCENE, and a small span renderer turns the
tuples into painted rows. The PNG writer is hand-rolled from the
standard library (zlib + struct) so the output is deterministic.

Output: <MAKEFUN_OUTPUT_DIR or /output>/entry.png
"""

import hashlib
import os
import struct
import zlib

# SHA-256 of the frozen 1024x1024 output (12,753 bytes). main() re-checks
# the written file against it so a rendering drift can never ship silently.
FROZEN_PNG_SHA256 = "6863628d39f6a3c1b41392863498e4ed88b56c1268d49450552b0473679c1317"
# Expected byte size of the frozen output; verified together with the hash.
EXPECTED_PNG_SIZE = 12753

WIDTH = 1024
HEIGHT = 1024

# -- palette (r, g, b) -------------------------------------------------------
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
YARN_STRING = (170, 50, 55)

# -- scene: (kind, parameters..., colour) in paint order --------------------
# kinds: heart(cx, cy, s) | tri(ax, ay, bx, by, cx, cy)
#        disc(cx, cy, r) | oval(cx, cy, rx, ry) | stroke(x0, y0, x1, y1, w)
SCENE = [
    ("heart", 120, 130, 42, PINK_SOFT),
    ("heart", 904, 120, 36, PINK_SOFT),
    ("heart", 880, 900, 40, PINK_SOFT),
    ("tri", 240, 420, 330, 190, 430, 380, ORANGE),       # left ear
    ("tri", 594, 380, 694, 190, 784, 420, ORANGE),       # right ear
    ("tri", 285, 380, 335, 245, 395, 360, PINK),         # left inner ear
    ("tri", 629, 360, 689, 245, 739, 380, PINK),         # right inner ear
    ("disc", 512, 570, 330, ORANGE),                     # head
    ("tri", 440, 300, 470, 250, 500, 300, ORANGE_DARK),  # forehead stripes
    ("tri", 512, 290, 540, 245, 568, 292, ORANGE_DARK),
    ("tri", 585, 305, 610, 262, 632, 312, ORANGE_DARK),
    ("oval", 420, 700, 130, 80, CREAM_FUR),              # cheeks / chin
    ("oval", 604, 700, 130, 80, CREAM_FUR),
    ("oval", 512, 760, 110, 70, CREAM_FUR),
    ("disc", 330, 660, 30, PINK_SOFT),                   # blush
    ("disc", 694, 660, 30, PINK_SOFT),
]

for _ex in (400, 624):                                    # big round eyes
    SCENE.append(("disc", _ex, 520, 64, WHITE))
    SCENE.append(("disc", _ex, 525, 32, DARK))
    SCENE.append(("disc", _ex - 12, 505, 12, WHITE))

SCENE += [
    ("tri", 478, 632, 546, 632, 512, 668, PINK),         # nose
    ("stroke", 512, 668, 480, 700, DARK, 4),             # mouth
    ("stroke", 512, 668, 544, 700, DARK, 4),
]

for _y0, _y1 in ((600, 570), (630, 620), (660, 670)):     # whiskers
    SCENE.append(("stroke", 200, _y0, 330, _y1, DARK, 3))
    SCENE.append(("stroke", 824, _y0, 694, _y1, DARK, 3))

SCENE += [
    ("disc", 838, 884, 72, RED_YARN),                    # ball of yarn
    ("stroke", 838, 820, 900, 884, YARN_STRING, 4),      # loose string
    ("stroke", 780, 850, 890, 920, YARN_STRING, 4),
    ("stroke", 770, 900, 830, 830, YARN_STRING, 4),
    ("stroke", 770, 884, 660, 800, YARN_STRING, 4),
]


# -- span generators: each yields (y, x0, x1) rows, half-open in x ---------
def circle_spans(cx, cy, r):
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        yield cy + dy, cx - dx, cx + dx + 1


def oval_spans(cx, cy, rx, ry):
    for dy in range(-ry, ry + 1):
        q = 1.0 - (dy / ry) ** 2
        dx = int(rx * (q ** 0.5)) if q > 0 else 0
        yield cy + dy, cx - dx, cx + dx + 1


def triangle_spans(ax, ay, bx, by, cx, cy):
    pts = sorted([(ax, ay), (bx, by), (cx, cy)], key=lambda p: p[1])
    (x0, y0), (x1, y1), (x2, y2) = pts

    def along(xa, ya, xb, yb, y):
        if yb == ya:
            return float(xa)
        return xa + (xb - xa) * (y - ya) / (yb - ya)

    for y in range(max(0, y0), min(HEIGHT, y2 + 1)):
        if y < y1:
            left = along(x0, y0, x2, y2, y)
            right = along(x0, y0, x1, y1, y)
        else:
            left = along(x0, y0, x2, y2, y)
            right = along(x1, y1, x2, y2, y)
        yield y, int(min(left, right)), int(max(left, right)) + 1


def heart_spans(cx, cy, s):
    yield from circle_spans(cx - s // 2, cy - s // 3, s // 2)
    yield from circle_spans(cx + s // 2, cy - s // 3, s // 2)
    yield from triangle_spans(cx - s, cy - s // 4, cx + s, cy - s // 4,
                              cx, cy + s)


def stroke_spans(x0, y0, x1, y1, width):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / steps
        px = round(x0 + (x1 - x0) * t)
        py = round(y0 + (y1 - y0) * t)
        yield from circle_spans(px, py, width)


def spans_for(op):
    kind = op[0]
    if kind == "disc":
        return circle_spans(op[1], op[2], op[3])
    if kind == "oval":
        return oval_spans(op[1], op[2], op[3], op[4])
    if kind == "tri":
        return triangle_spans(op[1], op[2], op[3], op[4], op[5], op[6])
    if kind == "heart":
        return heart_spans(op[1], op[2], op[3])
    if kind == "stroke":
        return stroke_spans(op[1], op[2], op[3], op[4], op[6])
    raise ValueError("unknown scene op %r" % (kind,))


# -- renderer ----------------------------------------------------------------
def paint(buf, spans, rgb):
    fill = bytes(rgb)
    for y, x0, x1 in spans:
        if y < 0 or y >= HEIGHT:
            continue
        x0 = max(0, x0)
        x1 = min(WIDTH, x1)
        if x1 <= x0:
            continue
        start = (y * WIDTH + x0) * 3
        buf[start:start + (x1 - x0) * 3] = fill * (x1 - x0)


def render():
    buf = bytearray(WIDTH * HEIGHT * 3)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        row = bytes(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t)
                    for i in range(3))
        buf[y * WIDTH * 3:(y + 1) * WIDTH * 3] = row * WIDTH
    for op in SCENE:
        colour = op[5] if op[0] == "stroke" else op[-1]
        paint(buf, spans_for(op), colour)
    return buf


# -- PNG writer --------------------------------------------------------------
def _png_chunk(kind, data):
    body = struct.pack(">I", len(data)) + kind + data
    return body + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def to_png(buf):
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = WIDTH * 3
    for y in range(HEIGHT):
        raw.append(0)  # filter: none
        raw += buf[y * stride:(y + 1) * stride]
    compressor = zlib.compressobj(9)
    payload = compressor.compress(bytes(raw)) + compressor.flush()
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _png_chunk(b"IHDR", header)
    out += _png_chunk(b"IDAT", payload)
    out += _png_chunk(b"IEND", b"")
    return bytes(out)


def verify_output(path, expected_sha256, expected_size):
    """Re-read the written PNG and prove it is the frozen output.

    Size first (cheap), then the SHA-256 digest. Any drift aborts the
    run instead of shipping a different picture.
    """
    with open(path, "rb") as check:
        written = check.read()
    if len(written) != expected_size:
        raise ValueError(
            "written entry.png has unexpected size: %d bytes" % len(written)
        )
    digest = hashlib.sha256(written).hexdigest()
    if digest != expected_sha256:
        raise ValueError("written entry.png does not match frozen SHA-256")
    return len(written)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    data = to_png(render())
    handle = open(path, "wb")
    handle.write(data)
    handle.close()
    os.chmod(path, 0o644)
    verify_output(path, FROZEN_PNG_SHA256, EXPECTED_PNG_SIZE)
    print("saved %s (%d bytes)" % (path, len(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

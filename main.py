#!/usr/bin/env python3
"""Cutest Cat Photo Contest — program-drawn ginger kitten portrait.

Draws one 1024x1024 cute cat portrait (flat illustration, warm sunlit
scene) and writes it to $MAKEFUN_OUTPUT_DIR/entry.png (default /output).

Stdlib only: math, os, struct, zlib. The PNG is hand-encoded (no Pillow).
Deterministic: no randomness, no timestamps, fixed zlib level.
"""

import math
import os
import struct
import zlib

W = H = 1024


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _blend(self, o, rgb, a):
        if a <= 0.0:
            return
        if a >= 1.0:
            self.px[o:o + 3] = bytes(rgb)
            return
        p = self.px
        p[o] = int(p[o] + (rgb[0] - p[o]) * a + 0.5)
        p[o + 1] = int(p[o + 1] + (rgb[1] - p[o + 1]) * a + 0.5)
        p[o + 2] = int(p[o + 2] + (rgb[2] - p[o + 2]) * a + 0.5)

    def fill_span(self, y, x0, x1, rgb, alpha=1.0):
        """Fill the horizontal span [x0, x1) on row y, with sub-pixel
        feathering on the two edge pixels."""
        if y < 0 or y >= H or x1 <= x0:
            return
        x0 = max(x0, 0.0)
        x1 = min(x1, float(W))
        if x1 <= x0:
            return
        base = y * W * 3
        i0 = int(math.ceil(x0))
        i1 = int(math.floor(x1))
        if i1 > i0:
            if alpha >= 1.0:
                self.px[base + 3 * i0:base + 3 * i1] = bytes(rgb) * (i1 - i0)
            else:
                for i in range(i0, i1):
                    self._blend(base + 3 * i, rgb, alpha)
        li = int(math.floor(x0))
        if li < i0 and 0 <= li < W:
            cov = min(li + 1.0, x1) - x0
            self._blend(base + 3 * li, rgb, alpha * cov)
        ri = int(math.floor(x1))
        if ri >= i1 and ri != li and 0 <= ri < W:
            cov = x1 - max(ri, x0)
            if cov > 0.0:
                self._blend(base + 3 * ri, rgb, alpha * cov)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(H - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.fill_span(y, cx - dx, cx + dx, rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=1.0):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def rect(self, x0, y0, x1, y1, rgb, alpha=1.0):
        for y in range(max(0, int(y0)), min(H, int(y1))):
            self.fill_span(y, x0, x1, rgb, alpha)

    def poly(self, pts, rgb, alpha=1.0):
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(H - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                    xs.append(x1 + (yc - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_span(y, xs[k], xs[k + 1], rgb, alpha)

    def line(self, x0, y0, x1, y1, rgb, width=3.0, alpha=1.0):
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length))
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, rgb, alpha)

    def quad(self, p0, p1, p2, rgb, width=3.0, alpha=1.0):
        """Quadratic bezier stroke, sampled densely."""
        length = math.hypot(p2[0] - p0[0], p2[1] - p0[1]) + \
            math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(8, int(length))
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
            y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
            self.circle(x, y, r, rgb, alpha)

    def arc(self, cx, cy, r, a0, a1, rgb, width=3.0, alpha=1.0):
        """Circular arc stroke, angles in radians (y down, so 0..pi is the
        lower half)."""
        steps = max(8, int(abs(a1 - a0) * r))
        rr = width / 2.0
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        rr, rgb, alpha)

    def earc(self, cx, cy, rx, ry, a0, a1, rgb, width=3.0, alpha=1.0):
        """Elliptical arc stroke."""
        steps = max(8, int(abs(a1 - a0) * max(rx, ry)))
        rr = width / 2.0
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        rr, rgb, alpha)


# ---- palette -------------------------------------------------------------
CREAM_TOP = (255, 244, 216)
CREAM_BOT = (255, 226, 180)
GLOW = (255, 255, 255)
BOKEH = (255, 250, 235)
FUR = (240, 190, 120)
FUR_DARK = (222, 168, 100)
FUR_LIGHT = (252, 230, 184)
STRIPE = (214, 150, 80)
EAR_PINK = (244, 170, 170)
SAGE = (168, 184, 154)
SAGE_DARK = (138, 158, 124)
IRIS = (233, 164, 62)
RIM = (96, 58, 24)
PUPIL = (30, 20, 15)
WHITE = (255, 255, 255)
NOSE = (233, 122, 132)
MOUTH = (120, 80, 60)
BLUSH = (245, 168, 158)
WHISKER = (190, 160, 130)
YARN = (250, 240, 222)
YARN_LINE = (214, 194, 168)
TOE = (214, 180, 150)
SHADOW = (90, 60, 30)


def draw():
    c = Canvas()

    # --- warm cream gradient background ----------------------------------
    for y in range(H):
        t = y / (H - 1)
        rgb = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t + 0.5)
                    for i in range(3))
        c.px[y * W * 3:(y + 1) * W * 3] = bytes(rgb) * W

    # --- soft sun glow behind the cat ------------------------------------
    c.ellipse(512, 380, 430, 410, GLOW, alpha=0.10)

    # --- dreamy bokeh circles --------------------------------------------
    for (x, y, r, a) in [
            (150, 180, 70, 0.20), (880, 150, 55, 0.18), (920, 420, 80, 0.16),
            (90, 480, 60, 0.18), (830, 700, 45, 0.20), (180, 720, 50, 0.16),
            (700, 120, 40, 0.22), (330, 110, 35, 0.20), (960, 620, 38, 0.18),
            (70, 300, 42, 0.16)]:
        c.circle(x, y, r, BOKEH, alpha=a)

    # --- body and chest ----------------------------------------------------
    c.ellipse(512, 800, 270, 190, FUR)
    c.ellipse(512, 800, 180, 130, FUR_LIGHT)

    # --- ears (behind the head) -------------------------------------------
    c.poly([(330, 210), (300, 60), (470, 160)], FUR)
    c.poly([(694, 210), (724, 60), (554, 160)], FUR)
    c.poly([(345, 195), (318, 95), (440, 165)], EAR_PINK)
    c.poly([(679, 195), (706, 95), (584, 165)], EAR_PINK)

    # --- head (slightly darker outline, then fur) --------------------------
    c.ellipse(512, 400, 296, 266, FUR_DARK)
    c.ellipse(512, 400, 290, 260, FUR)

    # --- fluffy cheek tufts -------------------------------------------------
    c.poly([(232, 470), (196, 520), (238, 556)], FUR)
    c.poly([(792, 470), (828, 520), (786, 556)], FUR)

    # --- forehead tabby stripes --------------------------------------------
    c.quad((512, 178), (514, 212), (512, 244), STRIPE, width=16)
    c.quad((452, 188), (446, 220), (438, 250), STRIPE, width=14)
    c.quad((572, 188), (578, 220), (586, 250), STRIPE, width=14)

    # --- muzzle --------------------------------------------------------------
    c.ellipse(514, 545, 128, 88, FUR_LIGHT)

    # --- eyes (left one a touch lower: playful slight tilt) ------------------
    for (ex, ey) in [(410, 414), (614, 402)]:
        c.ellipse(ex, ey, 56, 72, RIM)
        c.ellipse(ex, ey, 48, 64, IRIS)
        c.ellipse(ex, ey + 14, 40, 48, (214, 138, 48), alpha=0.55)
        c.ellipse(ex, ey, 16, 42, PUPIL)
        # double highlights: big top-left, small bottom-right
        c.circle(ex - 16, ey - 24, 14, WHITE)
        c.circle(ex + 15, ey + 20, 6, WHITE)
        c.circle(ex - 4, ey - 34, 3, WHITE)
        # upper eyelid line
        c.earc(ex, ey, 58, 74, math.radians(195), math.radians(345),
               RIM, width=5)

    # --- blush cheeks ---------------------------------------------------------
    c.ellipse(352, 512, 46, 24, BLUSH, alpha=0.5)
    c.ellipse(672, 500, 46, 24, BLUSH, alpha=0.5)

    # --- nose, philtrum, omega mouth ------------------------------------------
    c.poly([(490, 512), (540, 512), (515, 540)], NOSE)
    c.ellipse(508, 516, 6, 4, WHITE, alpha=0.6)
    c.ellipse(500, 522, 3, 3, (160, 70, 80))
    c.ellipse(530, 522, 3, 3, (160, 70, 80))
    c.line(515, 540, 515, 556, MOUTH, width=4)
    c.arc(499, 556, 15, 0.15, math.pi - 0.15, MOUTH, width=4)
    c.arc(531, 556, 15, 0.15, math.pi - 0.15, MOUTH, width=4)

    # --- whiskers ---------------------------------------------------------------
    for (x0, y0, x1, y1) in [
            (392, 505, 258, 478), (390, 528, 262, 528), (394, 550, 272, 580)]:
        c.line(x0, y0, x1, y1, WHISKER, width=3, alpha=0.85)
        c.line(1024 - x0, y0, 1024 - x1, y1, WHISKER, width=3, alpha=0.85)

    # --- sage knitted blanket along the bottom -----------------------------------
    for x in range(0, W + 60, 60):
        c.circle(x, 852, 30, SAGE)
    c.rect(0, 852, W, H, SAGE)
    # knit stitch rows: little v's
    for row_y in (905, 955, 1005):
        off = 32 if (row_y // 50) % 2 else 0
        for x in range(off, W, 64):
            c.line(x - 9, row_y - 7, x, row_y + 4, SAGE_DARK, width=3,
                   alpha=0.7)
            c.line(x, row_y + 4, x + 9, row_y - 7, SAGE_DARK, width=3,
                   alpha=0.7)
    c.line(0, 895, W, 895, SAGE_DARK, width=3, alpha=0.35)
    c.line(0, 945, W, 945, SAGE_DARK, width=3, alpha=0.35)

    # --- soft shadow under paws and yarn ------------------------------------------
    c.ellipse(512, 905, 150, 26, SHADOW, alpha=0.12)

    # --- yarn ball, held between the front paws --------------------------------------
    c.circle(512, 772, 78, YARN)
    c.quad((446, 728), (512, 762), (578, 734), YARN_LINE, width=6)
    c.quad((440, 762), (512, 790), (584, 764), YARN_LINE, width=6)
    c.quad((448, 800), (512, 824), (576, 802), YARN_LINE, width=6)
    c.ellipse(488, 742, 20, 13, WHITE, alpha=0.5)
    # loose strand curling off to the right, over the blanket
    c.quad((578, 806), (660, 860), (724, 884), YARN_LINE, width=7)
    c.circle(724, 884, 9, YARN_LINE)

    # --- front paws together at bottom centre ----------------------------------------
    c.ellipse(448, 878, 78, 56, FUR_LIGHT)
    c.ellipse(576, 878, 78, 56, FUR_LIGHT)
    for px in (428, 468):
        c.line(px, 872, px, 902, TOE, width=4)
    for px in (556, 596):
        c.line(px, 872, px, 902, TOE, width=4)

    return c


def png_bytes(c):
    raw = b"".join(b"\x00" + bytes(c.px[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(draw())
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()

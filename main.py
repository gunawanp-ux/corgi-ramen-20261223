"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Draws one original 1024x1024 picture using ONLY the Python standard
library (the judging sandbox has no PIL): a tiny scanline raster canvas
rendered at 2x and box-downscaled for smooth edges, plus a pure-Python
PNG encoder (zlib + struct). Deterministic, no network, no assets.
Writes /output/entry.png in the sandbox, ./preview.png locally.
MAKEFUN_OUTPUT_DIR overrides the output directory (used for testing).
"""
import math
import os
import random
import struct
import zlib

S = 2  # supersample factor; final image is 1024x1024
SIZE = 1024
PX = SIZE * S


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """Minimal RGB raster canvas; coordinates are in 1024-space."""

    def __init__(self):
        self.buf = bytearray(PX * PX * 3)
        self.clip = None  # optional (cx, cy, r) circular clip, 1024-space

    def _span(self, py, x0, x1, color):
        """Fill pixel row py from pixel x0 to x1 inclusive."""
        if py < 0 or py >= PX:
            return
        if self.clip is not None:
            cx, cy, r = self.clip
            dy = (py + 0.5) / S - cy
            if abs(dy) >= r:
                return
            dx = math.sqrt(r * r - dy * dy)
            x0 = max(x0, int((cx - dx) * S))
            x1 = min(x1, int((cx + dx) * S))
        x0 = max(0, x0)
        x1 = min(PX - 1, x1)
        if x1 < x0:
            return
        base = (py * PX + x0) * 3
        n = x1 - x0 + 1
        if len(color) == 3 or color[3] >= 255:
            self.buf[base:base + n * 3] = bytes(color[:3]) * n
        else:
            a = color[3] / 255.0
            buf = self.buf
            for i in range(base, base + n * 3, 3):
                buf[i] = int(color[0] * a + buf[i] * (1 - a))
                buf[i + 1] = int(color[1] * a + buf[i + 1] * (1 - a))
                buf[i + 2] = int(color[2] * a + buf[i + 2] * (1 - a))

    def gradient(self, top, bottom):
        for py in range(PX):
            self._span(py, 0, PX - 1, lerp(top, bottom, py / PX))

    def rect(self, x0, y0, x1, y1, color):
        for py in range(int(y0 * S), int(y1 * S)):
            self._span(py, int(x0 * S), int(x1 * S) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for py in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            dy = ((py + 0.5) / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(py, int((cx - dx) * S), int((cx + dx) * S), color)

    def ellipse_box(self, box, color):
        x0, y0, x1, y1 = box
        self.ellipse((x0 + x1) / 2, (y0 + y1) / 2,
                     (x1 - x0) / 2, (y1 - y0) / 2, color)

    def ellipse_ring(self, cx, cy, rx, ry, width, color):
        irx, iry = max(1, rx - width), max(1, ry - width)
        for py in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            y = (py + 0.5) / S
            dy = (y - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            idy = (y - cy) / iry
            if abs(idy) < 1:
                idx = irx * math.sqrt(1 - idy * idy)
                self._span(py, int((cx - dx) * S), int((cx - idx) * S), color)
                self._span(py, int((cx + idx) * S), int((cx + dx) * S), color)
            else:
                self._span(py, int((cx - dx) * S), int((cx + dx) * S), color)

    def ellipse_outline_box(self, box, width, color):
        x0, y0, x1, y1 = box
        self.ellipse_ring((x0 + x1) / 2, (y0 + y1) / 2,
                          (x1 - x0) / 2, (y1 - y0) / 2, width, color)

    def polygon(self, points, color):
        ys = [p[1] for p in points]
        n = len(points)
        for py in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = (py + 0.5) / S
            nodes = []
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(py, int(nodes[i] * S), int(nodes[i + 1] * S), color)

    def line(self, points, width, color):
        r = width / 2
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(dist / max(1.0, r * 0.6)))
            for i in range(steps + 1):
                t = i / steps
                self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                             r, r, color)

    def arc(self, box, a0, a1, width, color):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        if a1 < a0:
            a1 += 360
        steps = max(8, int((a1 - a0) * max(rx, ry) / 90))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, width, color)

    def pieslice(self, box, a0, a1, color):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        pts = [(cx, cy)]
        for i in range(41):
            a = math.radians(a0 + (a1 - a0) * i / 40)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polygon(pts, color)

    def rounded_rect(self, box, radius, color, outline=None, width=0):
        if outline is not None:
            self.rounded_rect(box, radius, outline)
            x0, y0, x1, y1 = box
            self.rounded_rect((x0 + width, y0 + width, x1 - width, y1 - width),
                              max(1, radius - width), color)
            return
        x0, y0, x1, y1 = box
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        for py in range(int(y0 * S), int(y1 * S) + 1):
            y = (py + 0.5) / S
            inset = 0.0
            if y < y0 + r:
                dy = y - (y0 + r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif y > y1 - r:
                dy = y - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self._span(py, int((x0 + inset) * S), int((x1 - inset) * S), color)

    def save_png(self, path):
        """Box-downscale 2x and write a PNG with only zlib/struct."""
        buf, raw = self.buf, bytearray()
        stride = PX * 3
        for y in range(SIZE):
            raw.append(0)  # filter: none
            r0 = (2 * y) * stride
            r1 = r0 + stride
            row = bytearray(SIZE * 3)
            for x in range(SIZE):
                i = r0 + x * 6
                j = r1 + x * 6
                o = x * 3
                row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
                row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
                row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
            raw += row

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
               + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


def star(c, cx, cy, r, color):
    pts = []
    for i in range(8):
        a = math.radians(i * 45 - 90)
        rad = r if i % 2 == 0 else r * 0.3
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    c.polygon(pts, color)


def rot(x, y, cx, cy, deg):
    a = math.radians(deg)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


def draw_cabin(c):
    c.gradient((38, 74, 96), (18, 40, 62))
    # solid muted seams: translucent stamped lines would accumulate opaque
    for x in (64, 760, 900):
        c.line([(x, 0), (x, 1024)], 4, (66, 102, 124))
    for y in (120, 860):
        c.line([(0, y), (1024, y)], 4, (24, 50, 70))
    for x in (64, 760, 900):
        for y in range(60, 1000, 92):
            c.ellipse(x, y, 5, 5, (160, 182, 200, 160))
    # control panel, top right
    c.rounded_rect((796, 92, 972, 252), 22, (24, 44, 66),
                   outline=(120, 150, 175), width=5)
    c.rounded_rect((820, 116, 948, 186), 10, (10, 34, 40))
    wave = [(828 + i * 11, 152 - 20 * math.sin(i * 0.9)) for i in range(11)]
    c.line(wave, 5, (90, 240, 200))
    for i, col in enumerate([(255, 96, 96), (255, 205, 80), (110, 235, 140),
                             (110, 190, 255)]):
        bx = 836 + i * 34
        c.ellipse(bx, 213, 11, 11, col)
        c.ellipse_ring(bx, 213, 11, 11, 3, (10, 20, 30))
    # warning stripe strip, bottom
    for i in range(-2, 18):
        x = i * 72
        c.polygon([(x, 1010), (x + 36, 1010), (x + 62, 976), (x + 26, 976)],
                  (240, 190, 60, 200) if i % 2 == 0 else (30, 40, 54, 200))
    # floating sticky note with a paw print (rotated -14 degrees)
    ncx, ncy = 171, 881
    corners = [rot(x, y, ncx, ncy, -14)
               for x, y in [(98, 808), (244, 808), (244, 954), (98, 954)]]
    c.polygon(corners, (255, 232, 140))
    px, py = rot(ncx, ncy + 12, ncx, ncy, -14)
    c.ellipse(px, py, 21, 19, (196, 130, 60))
    for tx, ty in [(-33, -29), (-7, -43), (19, -41), (37, -23)]:
        px, py = rot(ncx + tx, ncy + ty, ncx, ncy, -14)
        c.ellipse(px, py, 11, 14, (196, 130, 60))


def draw_window(c):
    """Round porthole with Earth, stars and a metallic ring."""
    cx, cy, r = 372, 400, 318
    c.clip = (cx, cy, r)
    # space disc gradient
    for py in range(PX):
        c._span(py, 0, PX - 1, lerp((16, 24, 72), (4, 8, 34), py / PX))
    rng = random.Random(23)
    for _ in range(260):
        x, y = rng.uniform(40, 710), rng.uniform(70, 730)
        if math.hypot(x - cx, y - cy) < r - 6:
            rr = rng.choice([1.4, 1.8, 2.4, 3.2])
            c.ellipse(x, y, rr, rr,
                      rng.choice([(255, 255, 255), (255, 240, 200),
                                  (190, 220, 255)]))
    for sx, sy, sr in [(150, 190, 13), (590, 150, 10), (640, 560, 12),
                       (120, 600, 9), (470, 105, 8)]:
        star(c, sx, sy, sr, (255, 246, 210))
    # Earth: big curved limb filling lower-left of the window
    ex, ey, er = 150, 760, 430
    c.ellipse(ex, ey, er, er, (36, 108, 205))
    for blobs, col in [
        ([(150, 470, 62), (215, 455, 52), (245, 505, 48), (170, 525, 46)],
         (74, 178, 96)),
        ([(335, 580, 48), (395, 600, 42), (355, 635, 40)], (96, 196, 104)),
        ([(110, 640, 44), (165, 655, 38)], (232, 204, 130)),
        ([(455, 505, 36), (485, 540, 28)], (74, 178, 96)),
    ]:
        for bx, by, br in blobs:
            c.ellipse(bx, by, br, br * 0.78, col)
    # cloud swirls
    for (x0, y0, x1, y1, a0, a1) in [
            (90, 500, 330, 580, 190, 340), (240, 590, 520, 680, 180, 330),
            (60, 640, 300, 730, 195, 345), (330, 450, 560, 530, 200, 330)]:
        c.arc((x0, y0, x1, y1), a0, a1, 13, (255, 255, 255))
        c.arc((x0 + 26, y0 + 22, x1 - 20, y1 + 8), a0, a1, 8, (235, 246, 255))
    # atmosphere glow (layered translucent rings) + bright limb
    for wdt, alpha in [(34, 40), (22, 70), (12, 110)]:
        c.ellipse_ring(ex, ey, er + 8, er + 8, wdt, (120, 200, 255, alpha))
    c.ellipse_ring(ex, ey, er, er, 7, (140, 210, 255))
    c.clip = None
    # glass reflection (pre-blended solid colours, see seam note above)
    c.arc((cx - r + 38, cy - r + 38, cx + r - 38, cy + r - 38),
          205, 300, 15, (128, 152, 176))
    c.arc((cx - r + 70, cy - r + 70, cx + r - 70, cy + r - 70),
          215, 275, 8, (88, 112, 140))
    # metallic ring + bolts
    c.ellipse_ring(cx, cy, r + 34, r + 34, 34, (148, 164, 182))
    c.ellipse_ring(cx, cy, r + 50, r + 50, 8, (84, 100, 120))
    c.ellipse_ring(cx, cy, r + 16, r + 16, 6, (205, 218, 232))
    for i in range(12):
        a = math.radians(i * 30 + 15)
        bx, by = cx + (r + 34) * math.cos(a), cy + (r + 34) * math.sin(a)
        c.ellipse(bx, by, 11, 11, (96, 112, 132))
        c.ellipse_ring(bx, by, 11, 11, 3, (52, 64, 80))
        c.ellipse(bx - 1, by - 2, 4, 4, (210, 222, 236))


def noodle_strand(c, x0, y0, x1, y1, sag, color, width=7, waves=5):
    """Wavy noodle from (x0,y0) to (x1,y1) bowing downward by sag."""
    points = []
    dx, dy = x1 - x0, y1 - y0
    length = max(1.0, math.hypot(dx, dy))
    for i in range(61):
        t = i / 60
        w = 9 * math.sin(t * waves * 2 * math.pi)
        points.append((x0 + dx * t - dy / length * w,
                       y0 + dy * t + sag * math.sin(math.pi * t)
                       + dx / length * w))
    c.line(points, width, color)


def draw_corgi(c):
    """Floating corgi astronaut, centre-right, slurping ramen."""
    suit = (242, 245, 248)
    suit_shade = (196, 208, 220)
    suit_line = (110, 128, 148)
    fur = (226, 144, 62)
    fur_dark = (186, 104, 38)
    cream = (255, 240, 218)

    # soft shadow blob behind (layered translucent ellipses = float cue)
    for grow, alpha in [(64, 12), (44, 14), (24, 16), (4, 20)]:
        c.ellipse_box((470 - grow, 640 - grow, 980 + grow, 960 + grow),
                      (0, 0, 0, alpha))

    # backpack (life support) peeking behind body, right side
    c.rounded_rect((796, 470, 922, 712), 46, (214, 224, 234),
                   outline=suit_line, width=6)
    c.rounded_rect((822, 502, 896, 574), 16, (70, 150, 200))
    for i, col in enumerate([(255, 96, 96), (110, 235, 140), (255, 205, 80)]):
        c.ellipse(841 + i * 26, 605, 9, 9, col)
    c.line([(840, 640), (840, 686)], 6, suit_line)
    c.line([(876, 640), (876, 686)], 6, suit_line)
    # antenna with blinking tip
    c.line([(896, 486), (946, 392)], 7, suit_line)
    star(c, 947, 383, 30, (255, 170, 170))
    c.ellipse(947, 383, 15, 15, (255, 90, 90))
    c.ellipse_ring(947, 383, 15, 15, 4, (160, 40, 40))

    # stubby legs kicking in zero-g (suit trousers + boots)
    for (x0, y0, x1, y1, bx, by) in [(560, 742, 648, 848, 596, 858),
                                     (716, 758, 812, 838, 800, 846)]:
        c.rounded_rect((x0, y0, x1, y1), 40, suit, outline=suit_line, width=6)
        c.ellipse(bx + 3, by + 2, 55, 36, (232, 84, 72))
        c.ellipse_ring(bx + 3, by + 2, 55, 36, 6, (150, 44, 38))
        c.arc((bx - 52, by - 34, bx + 58, by + 38), 200, 320, 8,
              (255, 190, 180))
    # tail nub wagging out of the suit
    c.ellipse_box((818, 690, 886, 752), cream)
    c.ellipse_outline_box((818, 690, 886, 752), 5, fur_dark)

    # round suit body
    c.ellipse_box((520, 470, 858, 822), suit)
    c.ellipse_outline_box((520, 470, 858, 822), 7, suit_line)
    c.arc((548, 500, 830, 800), 300, 80, 20, suit_shade)
    # belly control panel with chunky buttons
    c.rounded_rect((612, 596, 764, 724), 28, (226, 234, 242),
                   outline=suit_line, width=6)
    for i, col in enumerate([(232, 84, 72), (255, 196, 64), (84, 196, 120)]):
        bx = 642 + i * 48
        c.ellipse(bx, 635, 17, 17, col)
        c.ellipse_ring(bx, 635, 17, 17, 4, (90, 104, 122))
        c.ellipse(bx - 3, 629, 5, 5, (255, 255, 255, 200))
    c.rounded_rect((636, 672, 740, 700), 10, (24, 52, 74))
    c.line([(646, 686), (676, 686), (690, 676), (706, 694), (730, 686)],
           5, (110, 240, 200))
    # mission patch: tiny bone planet
    c.ellipse(580, 572, 32, 32, (36, 84, 150))
    c.ellipse_ring(580, 572, 32, 32, 6, (255, 205, 80))
    c.ellipse(580, 572, 12, 12, cream)
    for px, py in [(564, 556), (564, 588), (596, 556), (596, 588)]:
        c.ellipse(px, py, 8, 8, cream)
    star(c, 598, 550, 9, (255, 240, 180))
    # hose from backpack to chest
    hose = [(820, 560), (872, 620), (848, 700), (776, 690)]
    c.line(hose, 20, (150, 168, 186))
    c.line(hose, 9, (196, 210, 224))

    # left arm stretched up-left, paw paddling (swimming in air)
    c.line([(566, 566), (470, 500)], 80, suit_line)
    c.line([(566, 566), (470, 500)], 66, suit)
    c.ellipse_box((404, 442, 500, 538), fur)
    c.ellipse_outline_box((404, 442, 500, 538), 6, fur_dark)
    for tx, ty in [(428, 468), (456, 456), (480, 470)]:
        c.ellipse(tx, ty, 13, 16, cream)
    c.ellipse_box((434, 490, 470, 524), (244, 170, 160))

    # ---- head inside helmet bubble ----
    hx, hy = 688, 372  # head centre
    for ex, flip in [(hx - 118, -1), (hx + 118, 1)]:
        ear = [(ex - 52, hy - 66), (ex + flip * 6, hy - 196),
               (ex + 56, hy - 52)]
        c.polygon(ear, fur)
        c.line(ear + [ear[0]], 5, fur_dark)
        c.polygon([(ex - 26, hy - 80), (ex + flip * 2, hy - 158),
                   (ex + 30, hy - 72)], (248, 186, 168))
    c.ellipse_box((hx - 148, hy - 128, hx + 148, hy + 138), fur)
    c.ellipse_outline_box((hx - 148, hy - 128, hx + 148, hy + 138), 6, fur_dark)
    # white blaze + muzzle
    c.polygon([(hx - 34, hy - 126), (hx + 34, hy - 126), (hx + 58, hy + 40),
               (hx - 58, hy + 40)], cream)
    c.ellipse_box((hx - 92, hy + 18, hx + 92, hy + 138), cream)
    for cx in (hx - 138, hx + 138):  # cheek fluff
        c.polygon([(cx, hy + 30), (cx + (34 if cx < hx else -34), hy + 74),
                   (cx, hy + 104)], fur)
    # happy closed-arc eyes (slurp bliss)
    for ex in (hx - 74, hx + 74):
        c.arc((ex - 30, hy - 46, ex + 30, hy + 14), 15, 165, 11, (52, 34, 24))
    c.arc((hx - 104, hy - 92, hx - 44, hy - 52), 200, 320, 8, fur_dark)
    c.arc((hx + 44, hy - 92, hx + 104, hy - 52), 220, 340, 8, fur_dark)
    for bx in (hx - 116, hx + 116):  # blush
        c.ellipse(bx, hy + 50, 30, 16, (250, 160, 140, 170))
    # nose + open slurping mouth around the noodles
    c.ellipse_box((hx - 30, hy + 34, hx + 30, hy + 72), (52, 34, 30))
    c.ellipse_box((hx - 18, hy + 40, hx + 2, hy + 54), (150, 120, 115))
    c.pieslice((hx - 46, hy + 62, hx + 46, hy + 140), 0, 180, (122, 52, 48))
    c.ellipse_box((hx - 26, hy + 104, hx + 26, hy + 136), (244, 130, 140))

    # helmet bubble over head
    c.ellipse_ring(hx, hy - 10, 196, 206, 10, (190, 222, 244))
    c.arc((hx - 176, hy - 196, hx + 176, hy + 176), 190, 285, 15,
          (238, 248, 253))
    c.arc((hx - 150, hy - 170, hx + 150, hy + 150), 205, 262, 8,
          (205, 228, 242))
    # helmet collar ring
    c.rounded_rect((hx - 150, hy + 150, hx + 150, hy + 206), 26,
                   (214, 224, 234), outline=suit_line, width=6)
    for i in range(5):
        c.ellipse(hx - 104 + i * 52, hy + 177, 9, 9, (120, 140, 160))

    # ---- ramen cup held low-left of mouth, chopsticks to mouth ----
    cup_x, cup_y = 470, 700  # cup top centre
    c.line([(812, 700), (640, 780)], 76, suit_line)
    c.line([(812, 700), (640, 780)], 62, suit)
    # cup body (tapered) with label stripes
    cup = [(cup_x - 108, cup_y), (cup_x + 108, cup_y),
           (cup_x + 78, cup_y + 168), (cup_x - 78, cup_y + 168)]
    c.polygon(cup, (232, 84, 72))
    c.line(cup + [cup[0]], 5, (150, 44, 38))
    c.polygon([(cup_x - 100, cup_y + 44), (cup_x + 100, cup_y + 44),
               (cup_x + 92, cup_y + 92), (cup_x - 92, cup_y + 92)],
              (255, 244, 220))
    c.ellipse(cup_x, cup_y + 70, 26, 18, (36, 108, 205))
    c.arc((cup_x - 44, cup_y + 58, cup_x + 44, cup_y + 86), 15, 165, 7,
          (255, 205, 80))
    for i in range(3):
        yy = cup_y + 116 + i * 18
        c.line([(cup_x - 58, yy), (cup_x + 58, yy)], 7, (255, 220, 190))
    # lid peeled back
    lid = [(cup_x - 108, cup_y), (cup_x - 196, cup_y - 62),
           (cup_x - 150, cup_y + 16)]
    c.polygon(lid, (255, 214, 120))
    c.line(lid + [lid[0]], 4, (190, 140, 60))
    # broth surface + noodle mound + egg + narutomaki + peas
    c.ellipse_box((cup_x - 112, cup_y - 34, cup_x + 112, cup_y + 34),
                  (246, 190, 96))
    c.ellipse_outline_box((cup_x - 112, cup_y - 34, cup_x + 112, cup_y + 34),
                          6, (190, 120, 50))
    for i in range(7):
        yy = cup_y - 20 + i * 7
        noodle_strand(c, cup_x - 88, yy, cup_x + 88, yy, 6,
                      (255, 226, 150), width=6, waves=6)
    c.ellipse_box((cup_x + 38, cup_y - 30, cup_x + 96, cup_y + 12),
                  (255, 252, 244))
    c.ellipse_outline_box((cup_x + 38, cup_y - 30, cup_x + 96, cup_y + 12),
                          4, (220, 200, 170))
    c.ellipse_box((cup_x + 56, cup_y - 20, cup_x + 82, cup_y + 4),
                  (255, 176, 64))
    c.ellipse_box((cup_x - 92, cup_y - 26, cup_x - 44, cup_y + 14),
                  (255, 252, 244))
    c.ellipse_outline_box((cup_x - 92, cup_y - 26, cup_x - 44, cup_y + 14),
                          4, (220, 200, 170))
    c.arc((cup_x - 80, cup_y - 16, cup_x - 56, cup_y + 6), 0, 300, 6,
          (248, 130, 160))
    for px, py in [(cup_x - 20, cup_y - 8), (cup_x + 8, cup_y + 8),
                   (cup_x - 36, cup_y + 12)]:
        c.ellipse(px, py, 10, 10, (96, 196, 104))
    # paw gripping cup side
    c.ellipse_box((cup_x + 72, cup_y + 58, cup_x + 152, cup_y + 138), fur)
    c.ellipse_outline_box((cup_x + 72, cup_y + 58, cup_x + 152, cup_y + 138),
                          6, fur_dark)
    for tx in (cup_x + 96, cup_x + 122):
        c.line([(tx, cup_y + 74), (tx, cup_y + 104)], 5, fur_dark)

    # chopsticks from paw area up to mouth, lifting a noodle bundle
    mouth = (hx - 6, hy + 96)
    stick_top = (566, 560)
    for off in (-16, 16):
        c.line([(stick_top[0] + off, stick_top[1]),
                (cup_x + 30 + off, cup_y - 6)], 16, (120, 72, 36))
        c.line([(stick_top[0] + off, stick_top[1]),
                (cup_x + 30 + off, cup_y - 6)], 8, (196, 140, 84))
    # paw gripping the chopsticks at their top end
    c.ellipse_box((stick_top[0] - 42, stick_top[1] - 40,
                   stick_top[0] + 42, stick_top[1] + 36), fur)
    c.ellipse_outline_box((stick_top[0] - 42, stick_top[1] - 40,
                           stick_top[0] + 42, stick_top[1] + 36), 6, fur_dark)
    for tx in (stick_top[0] - 20, stick_top[0] + 4, stick_top[0] + 26):
        c.line([(tx, stick_top[1] - 26), (tx - 4, stick_top[1] + 8)],
               6, fur_dark)
    # noodles: cup -> chopstick tips -> mouth (the slurp)
    for dx in (-20, -10, 0, 10, 20):
        noodle_strand(c, cup_x + 24 + dx, cup_y - 14,
                      stick_top[0] + dx, stick_top[1] + 30, 26,
                      (255, 226, 150), width=9, waves=4)
        noodle_strand(c, stick_top[0] + dx, stick_top[1] + 24,
                      mouth[0] + dx // 2, mouth[1], 40,
                      (255, 232, 164), width=9, waves=4)
    # one rogue noodle escaping sideways with a droplet
    noodle_strand(c, cup_x - 60, cup_y - 20, 300, 560, -40,
                  (255, 226, 150), width=7, waves=5)
    c.ellipse_box((282, 540, 306, 574), (255, 214, 130))
    c.ellipse_outline_box((282, 540, 306, 574), 3, (210, 160, 80))

    # steam curls (also drifting sideways in zero-g)
    for sx, sy, flip in [(cup_x - 60, cup_y - 70, 1), (cup_x + 6, cup_y - 84, -1),
                         (cup_x + 66, cup_y - 66, 1)]:
        curl = [(sx + flip * 16 * math.sin(t * 2.4), sy - t * 74)
                for t in [i / 20 for i in range(21)]]
        c.line(curl, 8, (214, 230, 240))

    # floating broth droplets + a runaway pea + spoon drifting away
    for dx, dy, r in [(352, 640, 13), (402, 756, 10), (612, 492, 11),
                      (880, 300, 12), (250, 430, 10), (770, 180, 9)]:
        c.ellipse(dx, dy, r, r, (255, 214, 130))
        c.ellipse_ring(dx, dy, r, r, 3, (210, 160, 80))
        c.ellipse(dx - r // 3, dy - r // 3, r // 3, r // 3, (255, 246, 220))
    c.ellipse(920, 574, 14, 14, (96, 196, 104))
    c.ellipse_ring(920, 574, 14, 14, 4, (56, 140, 70))
    c.line([(150, 330), (214, 262)], 12, (190, 204, 218))
    c.ellipse_box((196, 214, 252, 282), (214, 226, 238))
    c.ellipse_outline_box((196, 214, 252, 282), 5, (140, 158, 178))
    c.ellipse_box((210, 230, 238, 266), (240, 246, 252))
    # motion arcs showing gentle spin
    for (a0, a1) in [(128, 168), (308, 348)]:
        c.arc((430, 300, 960, 900), a0, a1, 7, (116, 146, 168))


def main() -> None:
    c = Canvas()
    draw_cabin(c)
    draw_window(c)
    draw_corgi(c)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or (
        "/output" if os.path.isdir("/output") else ".")
    name = "preview.png" if out_dir == "." else "entry.png"
    size = c.save_png(os.path.join(out_dir, name))
    print(f"wrote {name}: {SIZE}x{SIZE} ({size} bytes)")


if __name__ == "__main__":
    main()

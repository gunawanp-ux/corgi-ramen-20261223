"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Draws one original 1024x1024 picture programmatically with PIL
(deterministic, no network, no external assets) and writes it to
/output/entry.png in the judging sandbox, or ./preview.png locally.
Rendered at 2x and downscaled for smooth edges.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2  # supersample factor; final image is 1024x1024
W = H = 1024 * S


def sc(v):
    return v * S


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(coords):
    return [(sc(x), sc(y)) for x, y in coords]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(img, top, bottom):
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp(top, bottom, y / H))


def star(d, cx, cy, r, color):
    d.polygon(pts([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
                   (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
                   (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
                   (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)]), fill=color)


def draw_window(img):
    """Round porthole with Earth, stars and a metallic ring."""
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy, r = 372, 400, 318
    # space disc
    space = Image.new("RGB", (W, H), (8, 14, 44))
    sd = ImageDraw.Draw(space)
    for y in range(H):
        sd.line([(0, y), (W, y)], fill=lerp((16, 24, 72), (4, 8, 34), y / H))
    rng = random.Random(23)
    for _ in range(260):
        x, y = rng.uniform(40, 710), rng.uniform(70, 730)
        if math.hypot(x - cx, y - cy) < r - 6:
            rr = rng.choice([1.4, 1.8, 2.4, 3.2])
            sd.ellipse(box(x - rr, y - rr, x + rr, y + rr),
                       fill=rng.choice([(255, 255, 255), (255, 240, 200),
                                        (190, 220, 255)]))
    for sx, sy, sr in [(150, 190, 13), (590, 150, 10), (640, 560, 12),
                       (120, 600, 9), (470, 105, 8)]:
        star(sd, sx, sy, sr, (255, 246, 210))
    # Earth: big curved limb filling lower-left of the window
    ex, ey, er = 150, 760, 430
    sd.ellipse(box(ex - er, ey - er, ex + er, ey + er), fill=(36, 108, 205))
    sd.ellipse(box(ex - er, ey - er, ex + er, ey + er),
               outline=(140, 210, 255), width=sc(7))
    # continents as overlapping rounded blobs
    for blobs, col in [
        ([(150, 470, 62), (215, 455, 52), (245, 505, 48), (170, 525, 46)],
         (74, 178, 96)),
        ([(335, 580, 48), (395, 600, 42), (355, 635, 40)], (96, 196, 104)),
        ([(110, 640, 44), (165, 655, 38)], (232, 204, 130)),
        ([(455, 505, 36), (485, 540, 28)], (74, 178, 96)),
    ]:
        for bx, by, br in blobs:
            sd.ellipse(box(bx - br, by - br * 0.78, bx + br, by + br * 0.78),
                       fill=col)
    # cloud swirls
    for (x0, y0, x1, y1, a0, a1) in [
            (90, 500, 330, 580, 190, 340), (240, 590, 520, 680, 180, 330),
            (60, 640, 300, 730, 195, 345), (330, 450, 560, 530, 200, 330)]:
        sd.arc(box(x0, y0, x1, y1), a0, a1, fill=(255, 255, 255), width=sc(13))
        sd.arc(box(x0 + 26, y0 + 22, x1 - 20, y1 + 8), a0, a1,
               fill=(235, 246, 255), width=sc(8))
    # atmosphere glow + terminator shade
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(ex - er - 16, ey - er - 16, ex + er + 16, ey + er + 16),
               outline=(120, 200, 255, 130), width=sc(22))
    space.paste(Image.alpha_composite(space.convert("RGBA"),
                                      glow.filter(ImageFilter.GaussianBlur(sc(10)))).convert("RGB"),
                (0, 0))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=255)
    img.paste(space, (0, 0), mask)
    # glass reflection
    d.arc(box(cx - r + 38, cy - r + 38, cx + r - 38, cy + r - 38),
          205, 300, fill=(255, 255, 255, 120), width=sc(16))
    d.arc(box(cx - r + 70, cy - r + 70, cx + r - 70, cy + r - 70),
          215, 275, fill=(255, 255, 255, 70), width=sc(9))
    # metallic ring + bolts
    d.ellipse(box(cx - r - 34, cy - r - 34, cx + r + 34, cy + r + 34),
              outline=(148, 164, 182), width=sc(34))
    d.ellipse(box(cx - r - 50, cy - r - 50, cx + r + 50, cy + r + 50),
              outline=(84, 100, 120), width=sc(8))
    d.ellipse(box(cx - r - 16, cy - r - 16, cx + r + 16, cy + r + 16),
              outline=(205, 218, 232), width=sc(6))
    for i in range(12):
        a = math.radians(i * 30 + 15)
        bx, by = cx + (r + 34) * math.cos(a), cy + (r + 34) * math.sin(a)
        d.ellipse(box(bx - 11, by - 11, bx + 11, by + 11),
                  fill=(96, 112, 132), outline=(52, 64, 80), width=sc(3))
        d.ellipse(box(bx - 4, by - 5, bx + 3, by + 2), fill=(210, 222, 236))


def draw_cabin(img):
    vertical_gradient(img, (38, 74, 96), (18, 40, 62))
    d = ImageDraw.Draw(img, "RGBA")
    # wall panels
    for x in (64, 760, 900):
        d.line([(sc(x), 0), (sc(x), H)], fill=(255, 255, 255, 26), width=sc(4))
    for y in (120, 860):
        d.line([(0, sc(y)), (W, sc(y))], fill=(0, 0, 0, 40), width=sc(4))
    # rivets along panel seams
    for x in (64, 760, 900):
        for y in range(60, 1000, 92):
            d.ellipse(box(x - 5, y - 5, x + 5, y + 5), fill=(160, 182, 200, 160))
    # control panel, top right: blinking lights + tiny screen graph
    d.rounded_rectangle(box(796, 92, 972, 252), radius=sc(22),
                        fill=(24, 44, 66), outline=(120, 150, 175), width=sc(5))
    d.rounded_rectangle(box(820, 116, 948, 186), radius=sc(10), fill=(10, 34, 40))
    wave = [(828 + i * 11, 152 - 20 * math.sin(i * 0.9)) for i in range(11)]
    d.line(pts(wave), fill=(90, 240, 200), width=sc(5), joint="curve")
    for i, col in enumerate([(255, 96, 96), (255, 205, 80), (110, 235, 140),
                             (110, 190, 255)]):
        bx = 836 + i * 34
        d.ellipse(box(bx - 11, 202, bx + 11, 224), fill=col,
                  outline=(10, 20, 30), width=sc(3))
    # warning stripe strip bottom
    for i in range(-2, 18):
        x = i * 72
        d.polygon(pts([(x, 1010), (x + 36, 1010), (x + 62, 976), (x + 26, 976)]),
                  fill=(240, 190, 60, 200) if i % 2 == 0 else (30, 40, 54, 200))
    # floating sticky note with a paw print
    note = Image.new("RGBA", (sc(150), sc(150)), (0, 0, 0, 0))
    nd = ImageDraw.Draw(note)
    nd.rounded_rectangle([0, 0, sc(146), sc(146)], radius=sc(8),
                         fill=(255, 232, 140, 255))
    nd.ellipse(box(52, 74, 94, 112), fill=(196, 130, 60))
    for tx, ty in [(38, 52), (64, 38), (90, 40), (108, 58)]:
        nd.ellipse(box(tx - 11, ty - 14, tx + 11, ty + 14), fill=(196, 130, 60))
    img.paste(note.rotate(14, expand=True, resample=Image.BICUBIC),
              (sc(96), sc(806)), note.rotate(14, expand=True,
                                              resample=Image.BICUBIC))


def noodle_strand(d, x0, y0, x1, y1, sag, color, width=7, waves=5):
    """Wavy noodle from (x0,y0) to (x1,y1) bowing downward by sag."""
    points = []
    for i in range(61):
        t = i / 60
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t + sag * math.sin(math.pi * t)
        # perpendicular wiggle
        dx, dy = x1 - x0, y1 - y0
        length = max(1.0, math.hypot(dx, dy))
        w = 9 * math.sin(t * waves * 2 * math.pi)
        points.append((x - dy / length * w, y + dx / length * w))
    d.line(pts(points), fill=color, width=sc(width), joint="curve")


def draw_corgi(img):
    """Floating corgi astronaut, centre-right, slurping ramen."""
    d = ImageDraw.Draw(img, "RGBA")
    suit = (242, 245, 248)
    suit_shade = (196, 208, 220)
    suit_line = (110, 128, 148)
    fur = (226, 144, 62)
    fur_dark = (186, 104, 38)
    cream = (255, 240, 218)

    # soft shadow blob behind (float cue)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(box(470, 640, 980, 960),
                                   fill=(0, 0, 0, 90))
    img.paste(Image.alpha_composite(img.convert("RGBA"),
                                    shadow.filter(ImageFilter.GaussianBlur(sc(38)))).convert("RGB"),
              (0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    # backpack (life support) peeking behind body, right side
    d.rounded_rectangle(box(796, 470, 922, 712), radius=sc(46),
                        fill=(214, 224, 234), outline=suit_line, width=sc(6))
    d.rounded_rectangle(box(822, 502, 896, 574), radius=sc(16),
                        fill=(70, 150, 200))
    for i, col in enumerate([(255, 96, 96), (110, 235, 140), (255, 205, 80)]):
        d.ellipse(box(832 + i * 26, 596, 850 + i * 26, 614), fill=col)
    d.line(pts([(840, 640), (840, 686)]), fill=suit_line, width=sc(6))
    d.line(pts([(876, 640), (876, 686)]), fill=suit_line, width=sc(6))
    # antenna with blinking tip
    d.line(pts([(896, 486), (946, 392)]), fill=suit_line, width=sc(7))
    d.ellipse(box(932, 368, 962, 398), fill=(255, 90, 90),
              outline=(160, 40, 40), width=sc(4))
    star(d, 947, 383, 30, (255, 170, 170))

    # stubby legs kicking in zero-g (suit trousers + boots)
    for (x0, y0, x1, y1, bx, by) in [(560, 742, 648, 848, 596, 858),
                                     (716, 758, 812, 838, 800, 846)]:
        d.rounded_rectangle(box(x0, y0, x1, y1), radius=sc(40),
                            fill=suit, outline=suit_line, width=sc(6))
        d.ellipse(box(bx - 52, by - 34, bx + 58, by + 38),
                  fill=(232, 84, 72), outline=(150, 44, 38), width=sc(6))
        d.arc(box(bx - 52, by - 34, bx + 58, by + 38), 200, 320,
              fill=(255, 190, 180), width=sc(8))
    # tail nub wagging out of the suit
    d.ellipse(box(818, 690, 886, 752), fill=cream, outline=fur_dark, width=sc(5))

    # round suit body
    d.ellipse(box(520, 470, 858, 822), fill=suit, outline=suit_line, width=sc(7))
    d.arc(box(548, 500, 830, 800), 300, 80, fill=suit_shade, width=sc(20))
    # belly control panel with chunky buttons
    d.rounded_rectangle(box(612, 596, 764, 724), radius=sc(28),
                        fill=(226, 234, 242), outline=suit_line, width=sc(6))
    for i, col in enumerate([(232, 84, 72), (255, 196, 64), (84, 196, 120)]):
        bx = 642 + i * 48
        d.ellipse(box(bx - 17, 618, bx + 17, 652), fill=col,
                  outline=(90, 104, 122), width=sc(4))
        d.ellipse(box(bx - 8, 624, bx + 2, 634), fill=(255, 255, 255, 200))
    d.rounded_rectangle(box(636, 672, 740, 700), radius=sc(10), fill=(24, 52, 74))
    d.line(pts([(646, 686), (676, 686), (690, 676), (706, 694), (730, 686)]),
           fill=(110, 240, 200), width=sc(5), joint="curve")
    # mission patch: tiny bone planet
    d.ellipse(box(548, 540, 612, 604), fill=(36, 84, 150),
              outline=(255, 205, 80), width=sc(6))
    d.ellipse(box(568, 560, 592, 584), fill=cream)
    for px, py in [(564, 556), (564, 588), (596, 556), (596, 588)]:
        d.ellipse(box(px - 8, py - 8, px + 8, py + 8), fill=cream)
    star(d, 598, 550, 9, (255, 240, 180))
    # hose from backpack to chest
    hose = [(820, 560), (872, 620), (848, 700), (776, 690)]
    d.line(pts(hose), fill=(150, 168, 186), width=sc(20), joint="curve")
    d.line(pts(hose), fill=(196, 210, 224), width=sc(9), joint="curve")

    # left arm stretched up-left, paw paddling (swimming in air)
    d.line(pts([(566, 566), (470, 500)]), fill=suit_line, width=sc(80))
    d.line(pts([(566, 566), (470, 500)]), fill=suit, width=sc(66))
    d.ellipse(box(404, 442, 500, 538), fill=fur, outline=fur_dark, width=sc(6))
    for tx, ty in [(428, 468), (456, 456), (480, 470)]:
        d.ellipse(box(tx - 13, ty - 16, tx + 13, ty + 16), fill=cream)
    d.ellipse(box(434, 490, 470, 524), fill=(244, 170, 160))

    # ---- head inside helmet bubble ----
    hx, hy = 688, 372  # head centre
    # ears (big corgi triangles) poking up inside helmet
    for ex, flip in [(hx - 118, -1), (hx + 118, 1)]:
        d.polygon(pts([(ex - 52, hy - 66), (ex + flip * 6, hy - 196),
                       (ex + 56, hy - 52)]), fill=fur, outline=fur_dark)
        d.polygon(pts([(ex - 26, hy - 80), (ex + flip * 2, hy - 158),
                       (ex + 30, hy - 72)]), fill=(248, 186, 168))
    # head
    d.ellipse(box(hx - 148, hy - 128, hx + 148, hy + 138), fill=fur,
              outline=fur_dark, width=sc(6))
    # white blaze + muzzle
    d.polygon(pts([(hx - 34, hy - 126), (hx + 34, hy - 126), (hx + 58, hy + 40),
                   (hx - 58, hy + 40)]), fill=cream)
    d.ellipse(box(hx - 92, hy + 18, hx + 92, hy + 138), fill=cream)
    # cheek fluff
    for cx in (hx - 138, hx + 138):
        d.polygon(pts([(cx, hy + 30), (cx + (34 if cx < hx else -34), hy + 74),
                       (cx, hy + 104)]), fill=fur)
    # happy closed-arc eyes (slurp bliss) with highlights
    for ex in (hx - 74, hx + 74):
        d.arc(box(ex - 30, hy - 46, ex + 30, hy + 14), 15, 165,
              fill=(52, 34, 24), width=sc(11))
    # brows raised in delight
    d.arc(box(hx - 104, hy - 92, hx - 44, hy - 52), 200, 320,
          fill=fur_dark, width=sc(8))
    d.arc(box(hx + 44, hy - 92, hx + 104, hy - 52), 220, 340,
          fill=fur_dark, width=sc(8))
    # blush
    for bx in (hx - 116, hx + 116):
        d.ellipse(box(bx - 30, hy + 34, bx + 30, hy + 66),
                  fill=(250, 160, 140, 170))
    # nose + open slurping mouth around the noodles
    d.ellipse(box(hx - 30, hy + 34, hx + 30, hy + 72), fill=(52, 34, 30))
    d.ellipse(box(hx - 18, hy + 40, hx + 2, hy + 54), fill=(150, 120, 115))
    d.pieslice(box(hx - 46, hy + 62, hx + 46, hy + 140), 0, 180,
               fill=(122, 52, 48), outline=(90, 36, 34))
    d.ellipse(box(hx - 26, hy + 104, hx + 26, hy + 136), fill=(244, 130, 140))

    # helmet bubble over head
    d.ellipse(box(hx - 196, hy - 216, hx + 196, hy + 196),
              outline=(190, 222, 244), width=sc(10))
    d.arc(box(hx - 176, hy - 196, hx + 176, hy + 176), 190, 285,
          fill=(255, 255, 255, 220), width=sc(18))
    d.arc(box(hx - 150, hy - 170, hx + 150, hy + 150), 205, 262,
          fill=(255, 255, 255, 130), width=sc(10))
    # helmet collar ring
    d.rounded_rectangle(box(hx - 150, hy + 150, hx + 150, hy + 206),
                        radius=sc(26), fill=(214, 224, 234),
                        outline=suit_line, width=sc(6))
    for i in range(5):
        bx = hx - 104 + i * 52
        d.ellipse(box(bx - 9, hy + 168, bx + 9, hy + 186), fill=(120, 140, 160))

    # ---- ramen cup held low-left of mouth, chopsticks to mouth ----
    cup_x, cup_y = 470, 700  # cup top centre
    # right arm reaching down to cup (short, below the belly panel)
    d.line(pts([(812, 700), (640, 780)]), fill=suit_line, width=sc(76))
    d.line(pts([(812, 700), (640, 780)]), fill=suit, width=sc(62))
    # cup body (tapered) with label stripes
    d.polygon(pts([(cup_x - 108, cup_y), (cup_x + 108, cup_y),
                   (cup_x + 78, cup_y + 168), (cup_x - 78, cup_y + 168)]),
              fill=(232, 84, 72), outline=(150, 44, 38))
    d.polygon(pts([(cup_x - 100, cup_y + 44), (cup_x + 100, cup_y + 44),
                   (cup_x + 92, cup_y + 92), (cup_x - 92, cup_y + 92)]),
              fill=(255, 244, 220))
    # label: mini planet + noodle swirl
    d.ellipse(box(cup_x - 26, cup_y + 52, cup_x + 26, cup_y + 88),
              fill=(36, 108, 205))
    d.arc(box(cup_x - 44, cup_y + 58, cup_x + 44, cup_y + 86), 15, 165,
          fill=(255, 205, 80), width=sc(7))
    for i in range(3):
        yy = cup_y + 116 + i * 18
        d.line(pts([(cup_x - 58, yy), (cup_x + 58, yy)]),
               fill=(255, 220, 190), width=sc(7))
    # lid peeled back
    d.polygon(pts([(cup_x - 108, cup_y), (cup_x - 196, cup_y - 62),
                   (cup_x - 150, cup_y + 16)]), fill=(255, 214, 120),
              outline=(190, 140, 60))
    # broth surface + noodle mound + egg + narutomaki + peas
    d.ellipse(box(cup_x - 112, cup_y - 34, cup_x + 112, cup_y + 34),
              fill=(246, 190, 96), outline=(190, 120, 50), width=sc(6))
    for i in range(7):
        yy = cup_y - 20 + i * 7
        noodle_strand(d, cup_x - 88, yy, cup_x + 88, yy, 6,
                      (255, 226, 150), width=6, waves=6)
    d.ellipse(box(cup_x + 38, cup_y - 30, cup_x + 96, cup_y + 12), fill=(255, 252, 244),
              outline=(220, 200, 170), width=sc(4))
    d.ellipse(box(cup_x + 56, cup_y - 20, cup_x + 82, cup_y + 4),
              fill=(255, 176, 64))
    d.ellipse(box(cup_x - 92, cup_y - 26, cup_x - 44, cup_y + 14),
              fill=(255, 252, 244), outline=(220, 200, 170), width=sc(4))
    d.arc(box(cup_x - 80, cup_y - 16, cup_x - 56, cup_y + 6), 0, 300,
          fill=(248, 130, 160), width=sc(6))
    for px, py in [(cup_x - 20, cup_y - 8), (cup_x + 8, cup_y + 8),
                   (cup_x - 36, cup_y + 12)]:
        d.ellipse(box(px - 10, py - 10, px + 10, py + 10), fill=(96, 196, 104))
    # paw gripping cup side
    d.ellipse(box(cup_x + 72, cup_y + 58, cup_x + 152, cup_y + 138),
              fill=fur, outline=fur_dark, width=sc(6))
    for tx in (cup_x + 96, cup_x + 122):
        d.line(pts([(tx, cup_y + 74), (tx, cup_y + 104)]),
               fill=fur_dark, width=sc(5))

    # chopsticks from paw area up to mouth, lifting a noodle bundle
    mouth = (hx - 6, hy + 96)
    stick_top = (566, 560)
    for off in (-16, 16):
        d.line(pts([(stick_top[0] + off, stick_top[1]),
                    (cup_x + 30 + off, cup_y - 6)]),
               fill=(120, 72, 36), width=sc(16))
        d.line(pts([(stick_top[0] + off, stick_top[1]),
                    (cup_x + 30 + off, cup_y - 6)]),
               fill=(196, 140, 84), width=sc(8))
    # paw gripping the chopsticks at their top end
    d.ellipse(box(stick_top[0] - 42, stick_top[1] - 40,
                  stick_top[0] + 42, stick_top[1] + 36),
              fill=fur, outline=fur_dark, width=sc(6))
    for tx in (stick_top[0] - 20, stick_top[0] + 4, stick_top[0] + 26):
        d.line(pts([(tx, stick_top[1] - 26), (tx - 4, stick_top[1] + 8)]),
               fill=fur_dark, width=sc(6))
    # noodles: cup -> chopstick tips -> mouth (the slurp)
    for i, dx in enumerate((-20, -10, 0, 10, 20)):
        noodle_strand(d, cup_x + 24 + dx, cup_y - 14,
                      stick_top[0] + dx, stick_top[1] + 30, 26,
                      (255, 226, 150), width=9, waves=4)
        noodle_strand(d, stick_top[0] + dx, stick_top[1] + 24,
                      mouth[0] + dx // 2, mouth[1], 40,
                      (255, 232, 164), width=9, waves=4)
    # one rogue noodle escaping sideways with a droplet
    noodle_strand(d, cup_x - 60, cup_y - 20, 300, 560, -40,
                  (255, 226, 150), width=7, waves=5)
    d.ellipse(box(282, 540, 306, 574), fill=(255, 214, 130),
              outline=(210, 160, 80), width=sc(3))

    # steam curls (also drifting sideways in zero-g)
    for sx, sy, flip in [(cup_x - 60, cup_y - 70, 1), (cup_x + 6, cup_y - 84, -1),
                         (cup_x + 66, cup_y - 66, 1)]:
        curl = [(sx + flip * 16 * math.sin(t * 2.4), sy - t * 74)
                for t in [i / 20 for i in range(21)]]
        d.line(pts(curl), fill=(255, 255, 255, 170), width=sc(9), joint="curve")

    # floating broth droplets + a runaway pea + spoon drifting away
    for dx, dy, r in [(352, 640, 13), (402, 756, 10), (612, 492, 11),
                      (880, 300, 12), (250, 430, 10), (770, 180, 9)]:
        d.ellipse(box(dx - r, dy - r, dx + r, dy + r), fill=(255, 214, 130),
                  outline=(210, 160, 80), width=sc(3))
        d.ellipse(box(dx - r // 2, dy - r // 2, dx, dy), fill=(255, 246, 220))
    d.ellipse(box(906, 560, 934, 588), fill=(96, 196, 104),
              outline=(56, 140, 70), width=sc(4))
    d.line(pts([(150, 330), (214, 262)]), fill=(190, 204, 218), width=sc(12))
    d.ellipse(box(196, 214, 252, 282), fill=(214, 226, 238),
              outline=(140, 158, 178), width=sc(5))
    d.ellipse(box(210, 230, 238, 266), fill=(240, 246, 252))
    # motion arcs showing gentle spin
    for (x0, y0, x1, y1, a0, a1) in [(430, 300, 960, 900, 128, 168),
                                      (430, 300, 960, 900, 308, 348)]:
        d.arc(box(x0, y0, x1, y1), a0, a1, fill=(255, 255, 255, 110),
              width=sc(8))


def main() -> None:
    img = Image.new("RGB", (W, H), (24, 52, 76))
    draw_cabin(img)
    draw_window(img)
    draw_corgi(img)
    img = img.resize((1024, 1024), Image.LANCZOS)
    out_dir = "/output" if os.path.isdir("/output") else "."
    name = "entry.png" if out_dir == "/output" else "preview.png"
    img.save(os.path.join(out_dir, name), optimize=True)
    print(f"wrote {name}: {img.size[0]}x{img.size[1]}")


if __name__ == "__main__":
    main()

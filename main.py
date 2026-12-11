#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- a surprise party for the forgotten leftover.

Draws one 1024x1024 PNG with only the Python standard library:
inside a dark fridge lit by its bulb, the other foods throw a birthday
party for the tub of leftovers nobody has touched in nine days.
Deterministic: every run writes the same bytes. No network access.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample, then box-downscale for soft edges
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)

# ------------------------------------------------------------------ palette
NAVY = (10, 16, 38)
NAVY2 = (18, 28, 58)
ICE_HI = (188, 224, 242)
ICE_LO = (104, 158, 198)
ICE_EDGE = (96, 140, 178)
STEEL = (58, 74, 96)
STEEL_HI = (110, 132, 158)
GLASS = (190, 228, 244)
INK = (24, 30, 46)
WHITE = (255, 255, 255)
CREAM = (255, 246, 224)
RED = (232, 64, 72)
PINK = (255, 138, 168)
ORANGE = (248, 140, 44)
YELLOW = (255, 204, 52)
GREEN = (84, 190, 92)
GREEN_D = (46, 140, 66)
TEAL = (40, 190, 190)
PURPLE = (150, 96, 220)
BLUE = (64, 130, 240)
BROWN = (140, 88, 50)
FUZZ = (122, 204, 110)
FUZZ_D = (74, 160, 84)


def _set(x, y, col, a=255):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 255:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            t = a / 255.0
            buf[i] = int(buf[i] * (1 - t) + col[0] * t)
            buf[i + 1] = int(buf[i + 1] * (1 - t) + col[1] * t)
            buf[i + 2] = int(buf[i + 2] * (1 - t) + col[2] * t)


def rect(x, y, w, h, col, a=255):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS), int((y + h) * SS)
    for yy in range(max(0, y0), min(CH, y1)):
        base = yy * CW
        for xx in range(max(0, x0), min(CW, x1)):
            _set(xx, yy, col, a)


def ellipse(cx, cy, rx, ry, col, a=255):
    x0, x1 = int((cx - rx) * SS), int((cx + rx) * SS)
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(max(0, y0), min(CH, y1 + 1)):
        dy = (yy / SS - cy) / ry
        if abs(dy) > 1:
            continue
        span = rx * math.sqrt(1 - dy * dy)
        for xx in range(max(0, int((cx - span) * SS)),
                        min(CW, int((cx + span) * SS) + 1)):
            _set(xx, yy, col, a)


def circle(cx, cy, r, col, a=255):
    ellipse(cx, cy, r, r, col, a)


def ring(cx, cy, r, wdt, col, a=255, a0=0.0, a1=360.0):
    steps = max(24, int(r * 2))
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + r * math.cos(t), cy + r * math.sin(t), wdt / 2, col, a)


def poly(pts, col, a=255):
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(pts)
    for yy in range(max(0, y0), min(CH, y1 + 1)):
        y = yy / SS
        nodes = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) / (yy2 - yy1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for xx in range(max(0, int(nodes[i] * SS)),
                            min(CW, int(nodes[i + 1] * SS) + 1)):
                _set(xx, yy, col, a)


def line(x1, y1, x2, y2, wdt, col, a=255):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(d * SS))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, col, a)


def rrect(x, y, w, h, r, col, a=255):
    rect(x + r, y, w - 2 * r, h, col, a)
    rect(x, y + r, w, h - 2 * r, col, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, a)


def outline_rrect(x, y, w, h, r, wdt, col, a=255):
    line(x + r, y, x + w - r, y, wdt, col, a)
    line(x + r, y + h, x + w - r, y + h, wdt, col, a)
    line(x, y + r, x, y + h - r, wdt, col, a)
    line(x + w, y + r, x + w, y + h - r, wdt, col, a)
    ring(x + r, y + r, r, wdt, col, a, 180, 270)
    ring(x + w - r, y + r, r, wdt, col, a, 270, 360)
    ring(x + w - r, y + h - r, r, wdt, col, a, 0, 90)
    ring(x + r, y + h - r, r, wdt, col, a, 90, 180)


def lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


# ------------------------------------------------------------- tiny 5x7 font
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    " ": ("00000",) * 7,
}


def text(s, cx, y, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, y + gy * scale, scale, scale, col)
        x += 6 * scale
    return w


# ------------------------------------------------------------ face helpers
def eyes(cx, cy, dx, r=11, look=0):
    for s in (-1, 1):
        circle(cx + s * dx, cy, r, WHITE)
        circle(cx + s * dx + look, cy + 2, r * 0.55, INK)
        circle(cx + s * dx + look + 3, cy - 2, r * 0.22, WHITE)


def smile(cx, cy, r, wdt=6, col=INK):
    ring(cx, cy - r * 0.35, r, wdt, col, 255, 25, 155)


def open_smile(cx, cy, r):
    ellipse(cx, cy, r, r * 0.8, (120, 40, 48))
    ellipse(cx, cy + r * 0.35, r * 0.6, r * 0.35, PINK)
    rect(cx - r, cy - r * 0.85, 2 * r, r * 0.5, (0, 0, 0), 0)


def cheeks(cx, cy, dx):
    ellipse(cx - dx, cy, 15, 9, PINK, 150)
    ellipse(cx + dx, cy, 15, 9, PINK, 150)


def party_hat(cx, top_y, w, h, col, stripe):
    poly([(cx - w / 2, top_y + h), (cx + w / 2, top_y + h), (cx, top_y)], col)
    for i in range(3):
        t = 0.3 + i * 0.24
        yy = top_y + h * t
        ww = w * t / 2
        line(cx - ww, yy, cx + ww, yy, 7, stripe)
    circle(cx, top_y, 11, YELLOW)


def arm(x1, y1, x2, y2, col, wdt=13):
    line(x1, y1, x2, y2, wdt, col)
    circle(x2, y2, wdt * 0.72, col)


# ------------------------------------------------------------------- scene
def draw():
    # dark kitchen around the fridge
    for i in range(64):
        rect(0, i * 16, W, 16, lerp(NAVY2, NAVY, i / 63))
    for sx, sy, sr in ((40, 120, 3), (980, 200, 3), (30, 520, 2),
                       (990, 640, 2), (46, 860, 3), (976, 900, 3)):
        circle(sx, sy, sr, (190, 210, 255), 140)

    # fridge body and glowing interior
    rrect(58, 30, 908, 964, 40, STEEL)
    rrect(58, 30, 908, 964, 40, STEEL_HI, 60)
    rect(58, 30, 908, 26, WHITE, 40)
    for i in range(56):
        rect(112, 84 + i * 15.3, 800, 15.3, lerp(ICE_HI, ICE_LO, i / 55))
    rect(112, 84, 26, 856, ICE_EDGE, 120)          # side shading
    rect(886, 84, 26, 856, ICE_EDGE, 120)
    rect(112, 84, 800, 22, ICE_EDGE, 90)
    outline_rrect(112, 84, 800, 856, 18, 5, ICE_EDGE)

    # bulb glow, top right
    for r, a in ((330, 14), (250, 20), (175, 28), (110, 40), (62, 60)):
        circle(846, 140, r, (255, 232, 160), a)
    circle(846, 140, 30, (255, 246, 200))
    circle(846, 140, 19, (255, 224, 110))
    rect(834, 100, 24, 18, STEEL_HI)

    # clock, top left: three o'clock sharp
    circle(192, 178, 52, WHITE)
    ring(192, 178, 52, 9, INK)
    for ang in range(0, 360, 30):
        t = math.radians(ang)
        circle(192 + 40 * math.cos(t), 178 + 40 * math.sin(t), 3.5, INK)
    line(192, 178, 192, 144, 8, INK)               # minute hand up
    line(192, 178, 224, 178, 10, RED)              # hour hand on 3
    circle(192, 178, 7, INK)

    # bunting swags
    cols = [RED, YELLOW, TEAL, PINK, PURPLE, ORANGE, GREEN, BLUE]
    for swag, (x0, x1, ytop, sag) in enumerate(
            ((130, 512, 128, 74), (512, 894, 128, 74))):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + (x1 - x0) * t,
                        ytop + sag * 4 * t * (1 - t)))
        for i in range(40):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 4, INK)
        for i in range(8):
            t = (i + 0.5) / 8
            bx = x0 + (x1 - x0) * t
            by = ytop + sag * 4 * t * (1 - t)
            poly([(bx - 24, by), (bx + 24, by), (bx, by + 52)],
                 cols[(i + swag * 3) % len(cols)])

    # SURPRISE ribbon
    poly([(330, 238), (694, 238), (724, 268), (694, 298), (330, 298),
          (300, 268)], RED)
    poly([(330, 238), (694, 238), (724, 268), (694, 298), (330, 298),
          (300, 268)], WHITE, 24)
    text("SURPRISE!", 512, 248, 6, WHITE)

    # clock again, on top of the bunting so 3:00 stays readable
    circle(192, 178, 52, WHITE)
    ring(192, 178, 52, 9, INK)
    for ang in range(0, 360, 30):
        t = math.radians(ang)
        circle(192 + 40 * math.cos(t), 178 + 40 * math.sin(t), 3.5, INK)
    line(192, 178, 192, 144, 8, INK)
    line(192, 178, 224, 178, 10, RED)
    circle(192, 178, 7, INK)

    # top shelf with sleepy jars who did not get the memo
    rect(126, 348, 772, 12, GLASS, 200)
    rect(126, 360, 772, 5, ICE_EDGE, 160)
    for jx, jcol, lid in ((168, (214, 84, 110), RED), (262, ORANGE, YELLOW),
                          (700, PURPLE, PINK), (792, TEAL, BLUE)):
        rrect(jx, 272, 66, 78, 12, jcol)
        rect(jx - 3, 258, 72, 20, lid)
        ring(jx + 20, 306, 9, 4, INK, 255, 15, 165)   # closed eye
        ring(jx + 46, 306, 9, 4, INK, 255, 15, 165)
        circle(jx + 33, 330, 5, INK)
    text("Z", 318, 300, 4, BLUE)

    # confetti in the party air
    conf = [(180, 430, RED), (300, 400, TEAL), (410, 420, ORANGE),
            (620, 405, PINK), (720, 440, YELLOW), (850, 420, GREEN),
            (240, 520, PURPLE), (800, 520, RED), (360, 500, BLUE),
            (668, 500, TEAL), (150, 610, YELLOW), (880, 610, ORANGE)]
    for cx, cy, col in conf:
        rect(cx - 9, cy - 4, 18, 8, col)
        circle(cx + 16, cy + 14, 5, col)
    for nx, ny in ((322, 452), (700, 462)):           # music notes
        ellipse(nx, ny, 13, 10, INK)
        line(nx + 12, ny - 2, nx + 12, ny - 44, 6, INK)
        poly([(nx + 12, ny - 44), (nx + 36, ny - 34), (nx + 12, ny - 22)], INK)

    # party shelf
    ellipse(512, 752, 392, 26, ICE_EDGE, 90)
    rect(122, 736, 780, 16, GLASS, 220)
    rect(122, 752, 780, 6, ICE_EDGE, 170)

    # ---- milk carton, left, cheering
    ellipse(232, 744, 78, 14, INK, 60)
    arm(182, 590, 132, 500, BLUE)
    arm(282, 590, 330, 496, BLUE)
    rrect(172, 500, 122, 240, 10, WHITE)
    poly([(172, 502), (294, 502), (262, 452), (204, 452)], BLUE)
    rect(204, 438, 58, 18, BLUE)
    rect(172, 640, 122, 100, BLUE, 70)
    eyes(233, 566, 25, 12, look=3)
    open_smile(233, 606, 15)
    cheeks(233, 596, 42)
    party_hat(233, 372, 76, 74, PINK, YELLOW)

    # ---- egg, front left, arms up
    ellipse(336, 744, 48, 11, INK, 60)
    arm(302, 668, 268, 606, ORANGE, 11)
    arm(370, 668, 402, 604, ORANGE, 11)
    ellipse(336, 668, 44, 62, CREAM)
    ellipse(336, 648, 30, 42, WHITE, 160)
    eyes(336, 656, 17, 9, look=3)
    open_smile(336, 688, 12)
    cheeks(336, 682, 30)
    party_hat(336, 556, 58, 58, TEAL, WHITE)

    # ---- the guest of honour: tub of nine-day-old leftovers
    ellipse(512, 748, 168, 17, INK, 70)
    poly([(392, 512), (632, 512), (660, 430), (420, 430)], (150, 205, 230), 120)
    arm(398, 624, 330, 548, FUZZ_D, 16)
    arm(626, 624, 694, 548, FUZZ_D, 16)
    # fuzzy mound rising out of the tub
    ellipse(512, 528, 128, 86, FUZZ)
    for bx, by, br in ((420, 500, 34), (468, 462, 40), (530, 452, 44),
                       (592, 478, 38), (614, 522, 32), (404, 542, 28)):
        circle(bx, by, br, FUZZ)
    for bx, by, br in ((448, 492, 17), (556, 470, 19), (600, 524, 15),
                       (430, 548, 14)):
        circle(bx, by, br, FUZZ_D, 130)
    for sx, sy in ((452, 430), (512, 414), (574, 434)):   # sprout hairs
        line(sx, sy + 26, sx - 8, sy, 6, GREEN_D)
        circle(sx - 10, sy - 4, 9, GREEN)
    line(428, 470, 386, 414, 15, CREAM)                   # drumstick bone
    circle(380, 408, 15, CREAM)
    circle(398, 400, 14, CREAM)
    eyes(512, 512, 40, 17, look=0)
    open_smile(512, 560, 24)
    cheeks(512, 552, 74)
    party_hat(512, 330, 92, 92, PURPLE, YELLOW)
    # translucent tub body
    poly([(380, 566), (644, 566), (622, 742), (402, 742)], (196, 232, 246), 205)
    poly([(380, 566), (644, 566), (622, 742), (402, 742)], WHITE, 40)
    line(380, 566, 644, 566, 10, ICE_EDGE)
    line(402, 742, 622, 742, 8, ICE_EDGE)
    rrect(442, 584, 140, 56, 8, CREAM)                    # the label
    outline_rrect(442, 584, 140, 56, 8, 4, ORANGE)
    text("DAY 9", 512, 596, 5, RED)

    # ---- pickle, right, mid-dance
    ellipse(742, 744, 62, 13, INK, 60)
    arm(700, 600, 648, 516, GREEN_D)
    arm(784, 600, 838, 522, GREEN_D)
    ellipse(742, 596, 54, 148, GREEN)
    ellipse(724, 596, 30, 132, (130, 220, 130), 130)
    for bx, by in ((716, 520), (762, 556), (720, 640), (766, 676),
                   (742, 716)):
        circle(bx, by, 8, GREEN_D, 150)
    eyes(742, 548, 22, 11, look=-3)
    open_smile(742, 588, 16)
    cheeks(742, 580, 38)
    party_hat(742, 392, 72, 70, ORANGE, TEAL)

    # ---- cheese wedge, front right
    ellipse(852, 744, 66, 12, INK, 60)
    arm(812, 682, 772, 622, ORANGE, 11)
    arm(892, 682, 922, 618, ORANGE, 11)
    poly([(792, 742), (912, 742), (912, 612)], YELLOW)
    poly([(792, 742), (912, 742), (912, 612)], ORANGE, 60)
    for hx, hy, hr in ((878, 700, 15), (902, 652, 11), (838, 724, 10)):
        circle(hx, hy, hr, ORANGE, 190)
    eyes(866, 668, 19, 9, look=-3)
    smile(866, 690, 16, 6)
    cheeks(866, 688, 33)
    party_hat(884, 548, 56, 56, RED, WHITE)

    # ---- tiny birthday cake on the shelf edge, one candle
    ellipse(512, 786, 104, 18, INK, 70)
    ellipse(512, 778, 100, 17, WHITE)
    ellipse(512, 774, 100, 17, (210, 230, 245))
    rrect(446, 716, 132, 56, 8, PINK)
    rect(446, 716, 132, 16, WHITE)
    for dx in (-48, -24, 0, 24, 48):
        circle(512 + dx, 734, 9, WHITE)
        circle(512 + dx, 712, 8, RED)
    rect(505, 664, 14, 44, TEAL)
    rect(505, 664, 5, 44, WHITE, 160)
    ellipse(512, 644, 13, 22, ORANGE)
    ellipse(512, 650, 7, 13, YELLOW)
    circle(512, 644, 34, (255, 220, 130), 70)

    # crisper drawer below, somebody asleep inside
    rrect(150, 792, 724, 128, 16, (170, 214, 236), 190)
    outline_rrect(150, 792, 724, 128, 16, 5, ICE_EDGE)
    rect(430, 806, 164, 14, ICE_EDGE, 200)
    circle(268, 872, 38, RED)                             # tomato
    poly([(268, 838), (246, 820), (262, 842), (268, 818), (276, 842),
          (292, 822)], GREEN_D)
    ring(252, 868, 9, 4, INK, 255, 15, 165)
    ring(284, 868, 9, 4, INK, 255, 15, 165)
    ellipse(756, 876, 52, 36, ORANGE)                     # carrot top-down
    for i in range(3):
        line(756, 848, 726 + i * 30, 812, 9, GREEN_D)
    ring(740, 872, 9, 4, INK, 255, 15, 165)
    ring(772, 872, 9, 4, INK, 255, 15, 165)
    text("Z", 330, 820, 4, BLUE)
    text("Z", 700, 824, 4, BLUE)

    # cold mist pooling at the bottom, dark corners
    for mx, my, mr in ((240, 928, 150), (512, 946, 190), (790, 928, 150)):
        ellipse(mx, my, mr, 34, WHITE, 46)
    rect(112, 84, 800, 856, NAVY, 0)
    for i in range(24):
        rect(112 + i * 3, 84, 3, 856, NAVY, int(70 * (1 - i / 24)))
        rect(912 - (i + 1) * 3, 84, 3, 856, NAVY, int(70 * (1 - i / 24)))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    out = os.environ.get("OUTPUT_PATH")
    if not out:
        outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        out = os.path.join(outdir, "entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_png(out)


if __name__ == "__main__":
    main()

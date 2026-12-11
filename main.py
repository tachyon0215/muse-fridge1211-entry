#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- caught in the act.

One deterministic illustration, drawn with nothing but the Python
standard library: a small scanline rasteriser on a supersampled pixel
buffer, encoded as PNG with zlib. No network, no external files, no
randomness -- every run writes exactly the same bytes.

The story, told without a single word: it is three in the morning
(the little alarm clock on the top shelf says so), the fridge bulb is
the only light in a dark kitchen, and a pickle in a burglar mask has
just been caught standing on the cake, fork in hand, frosting all
over its face, by the milk carton on night guard duty and its torch.
The eggs, as always, saw everything.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor, box-downscaled at the end

# ---------------------------------------------------------------- palette
INK = (16, 26, 38)          # outlines, almost-black blue
NIGHT_TOP = (17, 25, 48)
NIGHT_BOT = (7, 11, 22)
MINT = (168, 216, 205)      # fridge enamel
MINT_D = (116, 172, 166)
TEAL = (23, 66, 86)         # fridge interior
TEAL_D = (14, 44, 60)
TEAL_L = (35, 92, 112)
BULB = (255, 226, 150)
GLOW = (255, 205, 110)
GLASS = (170, 220, 228)
CREAM = (252, 240, 214)
SPONGE = (246, 205, 145)
SPONGE_D = (228, 178, 112)
PINK = (244, 130, 160)
PINK_L = (252, 168, 190)
PINK_D = (216, 96, 132)
CHOC = (104, 60, 42)
CHERRY = (196, 34, 52)
CHERRY_L = (240, 92, 104)
PICKLE = (62, 158, 76)
PICKLE_L = (112, 196, 104)
PICKLE_D = (38, 116, 56)
MILK = (250, 250, 246)
MILK_D = (214, 224, 232)
BLUE = (46, 104, 196)
NAVY = (28, 42, 84)
GOLD = (250, 196, 64)
RED = (208, 52, 52)
SILVER = (198, 210, 220)
SILVER_D = (140, 156, 170)
EGG = (250, 238, 218)
CARTON = (150, 160, 178)
BEAM = (255, 224, 140)


class Canvas:
    def __init__(self):
        self.w, self.h = W * SS, H * SS
        self.buf = bytearray(self.w * self.h * 3)

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, color, alpha=1.0):
        y = int(round(y))
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.buf[i:i + n * 3] = bytes(color) * n
        else:
            r, g, b = color
            a, ia = alpha, 1.0 - alpha
            buf = self.buf
            for _ in range(n):
                buf[i] = int(r * a + buf[i] * ia)
                buf[i + 1] = int(g * a + buf[i + 1] * ia)
                buf[i + 2] = int(b * a + buf[i + 2] * ia)
                i += 3

    def snapshot(self):
        return bytes(self.buf)

    def punch(self, snap, cx, cy, rx, ry=None):
        """Restore an ellipse from an earlier snapshot (a real bite)."""
        ry = rx if ry is None else ry
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            if not 0 <= y < self.h:
                continue
            t = 1.0 - ((y - cy) / ry) ** 2
            if t < 0:
                continue
            dx = rx * math.sqrt(t)
            x0 = max(0, int(cx - dx))
            x1 = min(self.w - 1, int(cx + dx))
            i = (y * self.w + x0) * 3
            j = (y * self.w + x1 + 1) * 3
            self.buf[i:j] = snap[i:j]

    def clip_to(self, before, after, x0, y0, x1, y1):
        """In a box, restore `before` wherever `after` never changed it.

        Lets the cake's bite be painted freely, then clipped back to
        the cake's own silhouette.
        """
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            i = (y * self.w + int(x0 * SS)) * 3
            end = (y * self.w + int(x1 * SS)) * 3
            while i <= end:
                if after[i:i + 3] == before[i:i + 3]:
                    self.buf[i:i + 3] = before[i:i + 3]
                i += 3

    # -- shapes (all coordinates in 1024-space) ------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            inset = 0.0
            if y < y0 + r:
                d = y0 + r - y
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif y > y1 - r:
                d = y - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self.span(yy, (x0 + inset) * SS, (x1 - inset) * SS, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            y = yy / SS
            t = 1.0 - ((y - cy) / ry) ** 2
            if t < 0:
                continue
            dx = rx * math.sqrt(t)
            self.span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS + 0.001
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * SS, xs[i + 1] * SS, color, alpha)

    def line(self, p1, p2, width, color, alpha=1.0):
        x1, y1 = p1
        x2, y2 = p2
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1.0
        px, py = -dy / n * width / 2, dx / n * width / 2
        self.poly([(x1 + px, y1 + py), (x2 + px, y2 + py),
                   (x2 - px, y2 - py), (x1 - px, y1 - py)], color, alpha)
        self.circle(x1, y1, width / 2, color, alpha)
        self.circle(x2, y2, width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = 40
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.poly(pts, color)


def eyes(c, cx, cy, gap, r, look_x=0, look_y=0, pupil=0.42):
    for s in (-1, 1):
        ex = cx + s * gap
        c.circle(ex, cy, r + 3, INK)
        c.circle(ex, cy, r, (255, 255, 255))
        c.circle(ex + look_x, cy + look_y, r * pupil, INK)
        c.circle(ex + look_x - r * 0.14, cy + look_y - r * 0.16,
                 r * 0.15, (255, 255, 255))


# ------------------------------------------------------------------- scene
def kitchen_and_fridge(c):
    for yy in range(H * SS):                       # dark kitchen
        t = yy / (H * SS)
        col = tuple(int(NIGHT_TOP[i] + (NIGHT_BOT[i] - NIGHT_TOP[i]) * t)
                    for i in range(3))
        c.span(yy, 0, W * SS - 1, col)
    c.ellipse(512, 1010, 520, 60, (0, 0, 0), 0.45)   # floor shadow
    # enamel shell, thick ink outline
    c.rrect(48, 16, 976, 1012, 44, INK)
    c.rrect(58, 26, 966, 1002, 38, MINT)
    c.rrect(58, 26, 966, 90, 38, (196, 232, 222))     # top sheen
    # interior cavity
    c.rrect(98, 66, 926, 966, 26, INK)
    c.rrect(106, 74, 918, 958, 22, TEAL)
    # side walls and ceiling give the box its depth
    c.poly([(106, 74), (164, 122), (164, 918), (106, 958)], TEAL_D)
    c.poly([(918, 74), (860, 122), (860, 918), (918, 958)], TEAL_D)
    c.poly([(106, 74), (918, 74), (860, 122), (164, 122)], (18, 54, 72))
    c.poly([(164, 918), (860, 918), (918, 958), (106, 958)], (12, 38, 52))
    for x in (300, 512, 724):                          # back-wall seams
        c.line((x, 130), (x, 910), 3, TEAL_D, 0.55)
    # the bulb: the only light in the house
    for i in range(7):                                 # soft falloff
        r = 450 - i * 58
        c.ellipse(512, 195, r, r * 0.84, GLOW, 0.075)
    c.poly([(472, 96), (552, 96), (536, 128), (488, 128)], INK)
    c.poly([(480, 100), (544, 100), (532, 126), (492, 126)], SILVER_D)
    c.circle(512, 158, 40, INK)
    c.circle(512, 158, 34, BULB)
    c.circle(500, 146, 11, (255, 248, 220))
    for a in range(0, 360, 45):                        # little rays
        r1, r2 = 56, 76
        c.line((512 + r1 * math.cos(math.radians(a)),
                158 + r1 * math.sin(math.radians(a))),
               (512 + r2 * math.cos(math.radians(a)),
                158 + r2 * math.sin(math.radians(a))), 6, GLOW, 0.8)


def shelf(c, y, x0=150, x1=874):
    c.poly([(x0, y), (x1, y), (x1 - 14, y + 20), (x0 + 14, y + 20)],
           GLASS, 0.35)
    c.rect(x0, y + 18, x1, y + 27, (200, 236, 242), 0.9)
    c.line((x0, y + 28), (x1, y + 28), 4, INK, 0.65)


def alarm_clock(c, cx=232, cy=258):
    for s in (-1, 1):                                  # bells and feet
        c.line((cx + s * 34, cy - 52), (cx + s * 62, cy - 84), 8, INK)
        c.ellipse(cx + s * 68, cy - 88, 30, 20, INK)
        c.ellipse(cx + s * 68, cy - 90, 24, 15, GOLD)
        c.line((cx + s * 38, cy + 62), (cx + s * 54, cy + 86), 9, INK)
    c.circle(cx, cy, 74, INK)
    c.circle(cx, cy, 66, RED)
    c.circle(cx, cy, 54, CREAM)
    for i in range(12):
        a = i * math.pi / 6
        big = i % 3 == 0
        r1 = 40 if big else 45
        c.line((cx + r1 * math.sin(a), cy - r1 * math.cos(a)),
               (cx + 50 * math.sin(a), cy - 50 * math.cos(a)),
               6 if big else 3, INK)
    c.line((cx, cy), (cx, cy - 44), 8, INK)            # minute: twelve
    c.line((cx, cy), (cx + 34, cy), 10, INK)           # hour: three
    c.circle(cx, cy, 8, RED)


def eggs(c):
    for i, (ex, look) in enumerate(((368, 7), (448, 8), (528, 6))):
        ey = 252 - (10 if i == 1 else 0)
        c.ellipse(ex, ey, 46, 58, INK)
        c.ellipse(ex, ey, 40, 52, EGG)
        c.ellipse(ex - 13, ey - 18, 12, 20, (255, 252, 244))
        eyes(c, ex, ey + 2, 15, 11, look_x=look, look_y=2, pupil=0.5)
        c.ellipse(ex + 4, ey + 26, 7, 9, INK)          # a shocked "o"
    c.poly([(322, 292), (574, 292), (556, 342), (340, 342)], INK)
    c.poly([(330, 296), (566, 296), (550, 336), (346, 336)], CARTON)
    for x in (392, 448, 504):
        c.line((x, 300), (x - 4, 332), 5, (116, 128, 148))


def jars(c):
    # jam jar, lid ajar, watching
    c.rrect(676, 238, 764, 342, 16, INK)
    c.rrect(683, 245, 757, 336, 13, (172, 36, 64))
    c.rrect(694, 256, 716, 326, 9, (226, 92, 116), 0.8)
    c.poly([(672, 232), (756, 214), (762, 240), (678, 256)], INK)
    c.poly([(680, 232), (750, 217), (754, 236), (684, 250)], GOLD)
    eyes(c, 722, 292, 16, 12, look_x=-6, look_y=3, pupil=0.5)
    # a bottle trying to look asleep
    c.rrect(792, 252, 856, 342, 14, INK)
    c.rrect(798, 258, 850, 336, 11, (44, 120, 92))
    c.rect(814, 204, 836, 262, INK)
    c.rect(818, 208, 832, 260, (44, 120, 92))
    c.rrect(810, 188, 840, 212, 6, RED)
    c.arc(812, 296, 10, 7, 15, 165, 5, INK)            # shut eyes
    c.arc(840, 296, 10, 7, 15, 165, 5, INK)


def cake(c):
    snap = c.snapshot()
    c.ellipse(392, 856, 300, 30, (0, 0, 0), 0.35)     # shadow
    c.ellipse(392, 838, 292, 38, INK)                  # plate
    c.ellipse(392, 832, 282, 33, (226, 238, 244))
    c.ellipse(392, 830, 238, 25, (196, 216, 228))
    x0, x1, top, bot = 168, 616, 596, 806
    c.ellipse(392, bot, 230, 42, INK)
    c.rect(x0 - 6, top, x1 + 6, bot, INK)
    # layers, bottom up
    c.ellipse(392, bot, 224, 38, SPONGE)
    c.rect(x0, 742, x1, bot, SPONGE)
    c.rect(x0, 722, x1, 746, PINK_D)                   # raspberry seam
    c.rect(x0, 656, x1, 726, CREAM)
    c.rect(x0, 638, x1, 660, CHOC)
    c.rect(x0, top, x1, 642, SPONGE)
    for x in range(196, 600, 36):                      # crumb speckle
        c.circle(x, 772 + (x * 7) % 22, 5, SPONGE_D)
        c.circle(x + 14, 686 + (x * 5) % 24, 4, (232, 214, 182))
    c.rect(x1 - 46, top, x1, bot, (0, 0, 0), 0.10)    # right shading
    c.rect(x0, top, x0 + 30, bot, (255, 255, 255), 0.13)
    # frosting pouring over the rim, uneven drips
    c.rect(x0 - 4, top - 6, x1 + 4, top + 34, PINK)
    drips = (104, 72, 122, 80, 110, 68, 128, 86, 100, 76, 116, 72, 104)
    for i, d in enumerate(drips):
        x = 188 + i * 36
        c.rrect(x - 15, top + 10, x + 15, top + d, 15, PINK)
    c.ellipse(392, top, 232, 62, INK)
    c.ellipse(392, top - 4, 224, 57, PINK_L)
    c.ellipse(340, top - 14, 150, 34, (255, 196, 212), 0.75)
    for i, (x, y) in enumerate(((222, 578), (292, 556), (368, 548),
                                (446, 552), (262, 606), (356, 614))):
        c.arc(x + 12, y - 22, 16, 20, -160, -30, 5, (52, 92, 52))
        c.circle(x, y, 24, INK)
        c.circle(x, y, 19, CHERRY)
        c.circle(x - 6, y - 7, 6, CHERRY_L)
    # the bite: exposed sponge first, then the real scalloped hole,
    # clipped back to the cake's silhouette so nothing floats
    whole = c.snapshot()
    bites = ((618, 580, 86), (664, 668, 70), (606, 724, 46))
    for cx, cy, r in bites:
        c.circle(cx - 20, cy, r, SPONGE_D)
        c.circle(cx - 20, cy, r - 10, SPONGE)
        c.circle(cx - 24, cy + 6, r - 30, CREAM)
    for cx, cy, r in bites:
        c.punch(snap, cx + 6, cy, r - 6)
    c.clip_to(snap, whole, 440, 470, 760, 800)
    # crumbs on the plate, evidence
    for x, y, r in ((596, 846, 9), (636, 832, 7), (560, 858, 6),
                    (668, 852, 8), (620, 866, 5)):
        c.circle(x, y, r, SPONGE_D)
        c.circle(x - 2, y - 3, r - 3, PINK)


def torch_beam(c):
    # a hard cone from the guard's torch straight onto the thief
    c.poly([(700, 608), (500, 330), (728, 272)], BEAM, 0.40)
    c.poly([(700, 608), (544, 338), (706, 302)], BEAM, 0.32)
    c.ellipse(614, 312, 118, 38, BEAM, 0.24)


def pickle_thief(c):
    cx = 618
    # legs and shoes, planted on the cake
    c.line((cx - 30, 596), (cx - 44, 648), 13, INK)
    c.line((cx + 34, 596), (cx + 58, 640), 13, INK)
    c.ellipse(cx - 58, 656, 34, 14, INK)
    c.ellipse(cx + 76, 648, 34, 14, INK)
    # raised arm: surrender
    c.polyline([(cx + 58, 486), (cx + 128, 430), (cx + 142, 362)], 14, INK)
    c.circle(cx + 144, 344, 23, INK)
    c.circle(cx + 144, 344, 17, PICKLE_L)
    # fork arm, still holding the evidence
    c.polyline([(cx - 58, 492), (cx - 128, 452), (cx - 150, 398)], 14, INK)
    c.line((cx - 138, 430), (cx - 196, 300), 11, SILVER_D)   # fork handle
    c.line((cx - 142, 426), (cx - 198, 302), 5, SILVER)
    for dx in (-20, -7, 7, 20):                               # tines
        c.line((cx - 196 + dx, 306), (cx - 210 + dx, 252), 7, SILVER)
    c.poly([(cx - 262, 300), (cx - 158, 272), (cx - 176, 340),
            (cx - 248, 352)], INK)                            # stolen chunk
    c.poly([(cx - 254, 302), (cx - 168, 278), (cx - 182, 332),
            (cx - 242, 344)], SPONGE)
    c.poly([(cx - 254, 302), (cx - 168, 278), (cx - 174, 302),
            (cx - 248, 326)], PINK)
    c.circle(cx - 206, 282, 17, INK)
    c.circle(cx - 206, 282, 13, CHERRY)
    c.circle(cx - 150, 398, 19, INK)                          # hand
    c.circle(cx - 150, 398, 14, PICKLE_L)
    # body
    c.ellipse(cx, 470, 80, 172, INK)
    c.ellipse(cx, 470, 72, 164, PICKLE)
    c.ellipse(cx - 18, 500, 42, 118, PICKLE_L, 0.75)
    c.ellipse(cx + 44, 480, 24, 130, PICKLE_D, 0.65)
    for x, y in ((cx - 46, 356), (cx + 38, 340), (cx - 54, 540),
                 (cx + 20, 586), (cx - 20, 616), (cx + 52, 528),
                 (cx + 6, 322)):
        c.ellipse(x, y, 9, 13, PICKLE_D)
        c.ellipse(x - 3, y - 4, 4, 6, PICKLE_L)
    c.arc(cx, 306, 16, 12, 200, 340, 7, PICKLE_D)             # stem curl
    # burglar mask
    c.poly([(cx - 78, 398), (cx + 84, 384), (cx + 118, 366),
            (cx + 96, 404), (cx + 122, 424), (cx + 80, 438),
            (cx - 76, 452)], INK)
    eyes(c, cx + 4, 418, 30, 21, look_x=9, look_y=3, pupil=0.38)
    c.arc(cx - 30, 372, 22, 12, 195, 330, 8, INK)             # brows up
    c.arc(cx + 42, 366, 22, 12, 210, 345, 8, INK)
    # frosting smeared round the mouth and dripping off the chin:
    # the joke's signature, kept on the face where it belongs
    for x, y, r in ((cx - 22, 486, 19), (cx + 4, 494, 24), (cx + 28, 488, 17),
                    (cx - 2, 522, 17), (cx + 22, 516, 12), (cx - 30, 510, 11)):
        c.circle(x, y, r, PINK)
    c.rrect(cx - 9, 518, cx + 7, 578, 8, PINK)                # one long drip
    c.rrect(cx + 18, 512, cx + 30, 548, 6, PINK)
    c.ellipse(cx + 3, 490, 14, 18, INK)                       # caught "o"
    c.ellipse(cx + 3, 498, 7, 8, (140, 60, 70))
    c.circle(cx - 56, 464, 9, PINK_L)                         # cheek smears
    c.circle(cx + 60, 456, 7, PINK)
    c.circle(cx - 44, 478, 6, PINK)


def milk_guard(c):
    x0, x1 = 768, 908
    cx = (x0 + x1) // 2
    c.ellipse(cx + 6, 862, 104, 20, (0, 0, 0), 0.35)
    # torch arm first, so the carton overlaps the shoulder
    c.polyline([(x0 + 16, 668), (736, 646), (722, 618)], 15, INK)
    c.poly([(692, 578), (752, 590), (746, 644), (690, 640)], INK)  # torch
    c.poly([(700, 586), (744, 596), (740, 636), (698, 632)], (64, 76, 96))
    c.rect(716, 588, 726, 640, GOLD)
    c.ellipse(694, 608, 15, 33, INK)
    c.ellipse(692, 608, 10, 26, BULB)
    c.ellipse(690, 608, 5, 15, (255, 248, 218))
    c.circle(728, 632, 16, INK)
    c.circle(728, 632, 11, MILK)
    # carton
    c.poly([(x0 - 6, 540), (x0 + 22, 462), (x1 - 22, 462), (x1 + 6, 540)], INK)
    c.poly([(x0, 538), (x0 + 26, 468), (cx, 468), (cx, 538)], MILK)
    c.poly([(cx, 468), (x1 - 26, 468), (x1, 538), (cx, 538)], MILK_D)
    c.rect(cx - 4, 442, cx + 4, 472, INK)                     # sealed ridge
    c.rrect(x0 - 6, 534, x1 + 6, 852, 12, INK)
    c.rrect(x0, 540, x1, 846, 9, MILK)
    c.rect(x1 - 34, 540, x1, 846, MILK_D)
    c.rect(x0, 756, x1, 846, BLUE)                            # blue foot band
    c.rect(x1 - 34, 756, x1, 846, (34, 78, 156))
    c.circle(cx - 6, 800, 30, (255, 255, 255))
    c.poly([(cx - 6, 778), (cx + 10, 802), (cx + 4, 818), (cx - 16, 818),
            (cx - 22, 802)], BLUE)                            # milk drop
    # guard cap perched on the carton's ridge, brim toward the thief
    c.poly([(cx - 78, 478), (cx - 62, 408), (cx + 44, 400), (cx + 58, 470)],
           INK)
    c.poly([(cx - 69, 472), (cx - 55, 416), (cx + 38, 409), (cx + 50, 466)],
           NAVY)
    c.poly([(cx - 72, 452), (cx + 53, 444), (cx + 56, 468), (cx - 76, 476)],
           (20, 30, 64))
    c.ellipse(cx - 82, 482, 58, 13, INK)                      # brim
    c.ellipse(cx - 82, 479, 50, 9, (36, 50, 92))
    c.star(cx - 10, 432, 17, GOLD)
    # face: unimpressed
    eyes(c, cx - 8, 592, 30, 19, look_x=-8, look_y=0, pupil=0.45)
    c.line((cx - 66, 552), (cx - 16, 570), 10, INK)           # brows down
    c.line((cx + 48, 552), (cx + 2, 570), 10, INK)
    c.ellipse(cx - 26, 644, 26, 11, (96, 108, 128))           # moustache
    c.ellipse(cx + 14, 644, 26, 11, (96, 108, 128))
    c.line((cx - 30, 676), (cx + 18, 676), 8, INK)            # flat mouth
    c.star(x0 + 30, 706, 20, INK)
    c.star(x0 + 30, 706, 16, GOLD)                            # badge
    # free arm akimbo
    c.polyline([(x1 - 8, 668), (x1 + 24, 722), (x1 - 10, 760)], 15, INK)
    c.circle(x1 - 12, 762, 16, INK)
    c.circle(x1 - 12, 762, 11, MILK)


def cold_air(c):
    for x, y, rx in ((240, 902, 130), (470, 922, 160), (700, 906, 130),
                     (360, 884, 90), (620, 886, 80)):
        c.ellipse(x, y, rx, 20, (210, 238, 246), 0.16)
    for x, y in ((206, 430), (262, 486), (838, 392), (196, 700),
                 (872, 700), (452, 404)):
        c.line((x - 9, y), (x + 9, y), 4, (220, 244, 250), 0.75)
        c.line((x, y - 9), (x, y + 9), 4, (220, 244, 250), 0.75)


def draw():
    c = Canvas()
    kitchen_and_fridge(c)
    alarm_clock(c)
    eggs(c)
    jars(c)
    shelf(c, 342)
    # crisper drawer under the main stage
    c.rrect(176, 884, 848, 950, 14, (16, 52, 70))
    c.rrect(176, 884, 848, 950, 14, GLASS, 0.14)
    c.rrect(452, 896, 572, 910, 7, (200, 230, 238), 0.7)
    shelf(c, 850)
    cake(c)
    torch_beam(c)
    pickle_thief(c)
    milk_guard(c)
    cold_air(c)
    return c


def encode_png(c):
    """Box-downscale the supersampled buffer and wrap it as a PNG."""
    sw = c.w
    raw = bytearray()
    buf = c.buf
    for y in range(H):
        raw.append(0)                                   # filter: none
        r0 = (y * SS * sw) * 3
        r1 = ((y * SS + 1) * sw) * 3
        for x in range(W):
            i = r0 + x * SS * 3
            j = r1 + x * SS * 3
            raw.append((buf[i] + buf[i + 3] + buf[j] + buf[j + 3] + 2) // 4)
            raw.append((buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4] + 2) // 4)
            raw.append((buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out, "wb") as f:
        f.write(encode_png(draw()))
    print("wrote", out)


if __name__ == "__main__":
    main()

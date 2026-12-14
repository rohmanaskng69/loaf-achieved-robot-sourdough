#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib scanline rasteriser (no Pillow in the grader image is assumed):
the scene is drawn at 2x and box-downsampled to a deterministic 1024x1024 PNG.
Composition follows the warm-3D hero-charm method: one round hero, face first,
the lopsided loaf as the single comedy prop below the chin, warm blurred
kitchen behind, zero text.
"""
import math
import os
import random
import struct
import zlib

SS = 2                 # supersample factor
W = 1024 * SS
H = 1024 * SS
rng = random.Random(20261214)


def C(hexstr):
    return (int(hexstr[0:2], 16), int(hexstr[2:4], 16), int(hexstr[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, rgb, alpha=255):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(rgb) * n
        else:
            px = self.px
            r, g, b = rgb
            ia = 255 - alpha
            for i in range(base, base + n * 3, 3):
                px[i] = (r * alpha + px[i] * ia) // 255
                px[i + 1] = (g * alpha + px[i + 1] * ia) // 255
                px[i + 2] = (b * alpha + px[i + 2] * ia) // 255

    def vgrad(self, y0, y1, top, bottom):
        for y in range(int(y0), int(y1)):
            t = (y - y0) / max(1, (y1 - y0))
            self.span(y, 0, W - 1, mix(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(y, cx - dx, cx + dx, rgb, alpha)

    def rrect(self, x0, y0, x1, y1, r, rgb, alpha=255):
        x0, y0, x1, y1, r = [v * SS for v in (x0, y0, x1, y1, r)]
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = (y0 + r - y) / r
                inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
            elif y > y1 - r:
                dy = (y - (y1 - r)) / r
                inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
            else:
                inset = 0
            self.span(y, x0 + inset, x1 - inset, rgb, alpha)

    def poly(self, pts, rgb, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], rgb, alpha)

    def capsule(self, x0, y0, x1, y1, w, rgb, alpha=255):
        x0, y0, x1, y1, w = [v * SS for v in (x0, y0, x1, y1, w)]
        r = w / 2
        vx, vy = x1 - x0, y1 - y0
        length2 = vx * vx + vy * vy or 1
        for y in range(int(min(y0, y1) - r), int(max(y0, y1) + r) + 1):
            if y < 0 or y >= H:
                continue
            for x in range(int(min(x0, x1) - r), int(max(x0, x1) + r) + 1):
                if x < 0 or x >= W:
                    continue
                t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
                dx = x - (x0 + t * vx)
                dy = y - (y0 + t * vy)
                if dx * dx + dy * dy <= r * r:
                    self.span(y, x, x, rgb, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, w, rgb, alpha=255):
        # thick elliptical arc, angles in degrees (0 = +x, clockwise, y down)
        steps = 90
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.capsule(prev[0], prev[1], p[0], p[1], w, rgb, alpha)
            prev = p

    def sphere(self, cx, cy, rx, ry, light, dark, lx=-0.34, ly=-0.40, steps=26):
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx + lx * rx * (1 - t), cy + ly * ry * (1 - t),
                         rx * t, ry * t, mix(light, dark, t ** 1.4))

    def glow(self, cx, cy, rx, ry, rgb, alpha=70, steps=22):
        for i in range(steps, 0, -1):
            t = i / steps
            self.ellipse(cx, cy, rx * t, ry * t, rgb,
                         int(alpha * (1 - t) + 4))


def flour_dust(cv, cx, cy, spread_x, spread_y, count, rmin=3, rmax=13,
               alpha=185, avoid=None):
    for _ in range(count):
        x = cx + rng.gauss(0, spread_x)
        y = cy + rng.gauss(0, spread_y)
        if avoid and avoid[0] < x < avoid[2] and avoid[1] < y < avoid[3]:
            continue
        r = rng.uniform(rmin, rmax)
        cv.ellipse(x, y, r, r * rng.uniform(0.45, 0.8), C("fffaf0"),
                   rng.randint(alpha - 45, alpha))


def draw():
    cv = Canvas()
    # ---- warm kitchen: wall, window glow, soft shelf, counter ----
    cv.vgrad(0, 830 * SS, C("f6ddba"), C("e8b183"))
    cv.glow(215, 250, 330, 320, C("fff3d0"), alpha=95)
    # window (soft, left) with warm panes
    cv.rrect(88, 92, 330, 430, 26, C("f9e7c4"), alpha=150)
    cv.rrect(112, 116, 196, 262, 14, C("ffeec9"), alpha=170)
    cv.rrect(222, 116, 306, 262, 14, C("ffe9bd"), alpha=170)
    cv.rrect(112, 288, 196, 406, 14, C("ffe3ae"), alpha=160)
    cv.rrect(222, 288, 306, 406, 14, C("ffdfa6"), alpha=160)
    cv.capsule(209, 108, 209, 414, 11, C("d9a86c"), alpha=120)
    cv.capsule(104, 275, 314, 275, 11, C("d9a86c"), alpha=120)
    cv.rrect(88, 92, 330, 430, 26, C("d9a86c"), alpha=0)
    # shelf with jars (right, kept quiet and soft-edged)
    for jx, jw, jh, col in [(726, 74, 118, "c98d5f"), (824, 62, 96, "b97e52"),
                            (902, 70, 128, "d29a68")]:
        cv.rrect(jx, 300 - jh, jx + jw, 300, 16, C(col), alpha=120)
        cv.rrect(jx + 8, 300 - jh - 18, jx + jw - 8, 300 - jh + 6, 8,
                 C("a8743f"), alpha=120)
    cv.rrect(700, 300, 996, 322, 8, C("b07a45"), alpha=150)
    for jx, jw, jh, col in [(748, 58, 84, "c08552"), (838, 76, 104, "cb925f")]:
        cv.rrect(jx, 470 - jh, jx + jw, 470, 14, C(col), alpha=95)
    cv.rrect(724, 470, 962, 490, 8, C("b07a45"), alpha=120)
    # hanging lamp glow, top right
    cv.capsule(858, 0, 858, 74, 7, C("8a5a33"), alpha=180)
    cv.poly([(798, 128), (918, 128), (884, 72), (832, 72)], C("d97b3f"), alpha=210)
    cv.glow(858, 150, 150, 90, C("ffd9a0"), alpha=80)
    # counter
    cv.vgrad(830 * SS, H, C("a96f3e"), C("7d4f28"))
    cv.span(830 * SS, 0, W - 1, C("c98d54"))
    for i in range(7):
        y = 856 + i * 24
        cv.capsule(0, y, 1024, y - 6, 3, C("8f5c30"), alpha=90)
    # contact shadow + flour spill on the counter
    cv.glow(512, 856, 300, 46, C("5e3a1c"), alpha=120)
    flour_dust(cv, 300, 848, 150, 12, 46, 4, 17, alpha=170)
    flour_dust(cv, 700, 852, 170, 12, 40, 4, 15, alpha=160)

    # ---- slumped flour sack at his feet (the fight he lost) ----
    cv.poly([(118, 840), (132, 756), (168, 716), (238, 708), (276, 752),
             (288, 840)], C("e9dcc3"))
    cv.poly([(132, 756), (168, 716), (238, 708), (276, 752), (262, 776),
             (150, 784)], C("dcc7a4"))
    cv.ellipse(204, 722, 46, 17, C("fffaf0"))          # flour heaped in the mouth
    cv.capsule(204, 762, 204, 812, 7, C("c98d54"))     # wheat stalk emblem
    for wy in (770, 786, 802):
        cv.capsule(204, wy, 186, wy - 14, 6, C("c98d54"))
        cv.capsule(204, wy, 222, wy - 14, 6, C("c98d54"))
    flour_dust(cv, 300, 830, 60, 10, 30, 4, 14, alpha=200)

    # ---- robot body ----
    # legs and boots on the counter
    cv.rrect(432, 778, 486, 838, 16, C("5d7186"))
    cv.rrect(538, 778, 592, 838, 16, C("5d7186"))
    cv.ellipse(452, 842, 46, 17, C("e07b39"))
    cv.ellipse(572, 842, 46, 17, C("e07b39"))
    # round body, sphere-shaded blue-grey (the one cool mass)
    cv.sphere(512, 668, 178, 168, C("c7d6e2"), C("7e97ab"))
    # apron with straps, pocket and a flour handprint
    cv.capsule(448, 548, 420, 636, 20, C("f3e9d2"))
    cv.capsule(576, 548, 604, 636, 20, C("f3e9d2"))
    cv.rrect(408, 612, 616, 812, 42, C("f7efdb"))
    cv.rrect(408, 612, 616, 812, 42, C("e2d3b4"), alpha=0)
    cv.rrect(462, 724, 562, 792, 16, C("efe2c6"))
    cv.capsule(462, 724, 562, 724, 6, C("d9c69c"))
    flour_dust(cv, 512, 700, 86, 74, 60, 3, 12, alpha=190)
    cv.ellipse(556, 668, 17, 21, C("fffaf0"), alpha=215)   # palm print
    for fx, fy in [(532, 640), (548, 632), (566, 632), (580, 642)]:
        cv.ellipse(fx, fy, 7, 11, C("fffaf0"), alpha=215)

    # ---- arms hoisting the board: elbows out so the effort reads ----
    cv.capsule(378, 614, 282, 726, 48, C("8fa9bd"))
    cv.capsule(282, 726, 292, 682, 44, C("8fa9bd"))
    cv.capsule(646, 614, 756, 742, 48, C("8fa9bd"))
    cv.capsule(756, 742, 738, 704, 44, C("8fa9bd"))
    cv.capsule(378, 614, 282, 726, 30, C("a9c0d2"))
    cv.capsule(646, 614, 756, 742, 30, C("a9c0d2"))

    # ---- head ----
    cv.capsule(512, 196, 512, 140, 13, C("5d7186"))          # antenna
    cv.sphere(512, 122, 27, 27, C("ffb066"), C("e07b39"))
    cv.ellipse(330, 372, 34, 56, C("f08c3c"))                # ear caps
    cv.ellipse(694, 372, 34, 56, C("f08c3c"))
    cv.ellipse(330, 372, 17, 34, C("c96a28"))
    cv.ellipse(694, 372, 17, 34, C("c96a28"))
    cv.sphere(512, 366, 192, 182, C("dce8f0"), C("93aebf"))
    # tilted mini chef hat, already losing its own fight
    cv.ellipse(418, 196, 86, 52, C("fffaf0"))
    cv.ellipse(372, 214, 52, 40, C("f7efdb"))
    cv.ellipse(466, 210, 56, 42, C("fffaf0"))
    cv.poly([(356, 238), (492, 218), (498, 258), (362, 278)], C("f1e5cb"))
    flour_dust(cv, 600, 230, 70, 34, 26, 3, 11, alpha=200)
    flour_dust(cv, 512, 196, 130, 22, 22, 3, 10, alpha=190)
    # face screen
    cv.rrect(382, 268, 642, 482, 74, C("1d2733"))
    cv.rrect(382, 268, 642, 340, 74, C("2b3a4a"), alpha=120)
    # one wide glowing eye, one proud squint
    cv.glow(462, 372, 52, 62, C("7fe7f2"), alpha=90)
    cv.ellipse(462, 372, 35, 47, C("8ff0f7"))
    cv.ellipse(450, 352, 13, 17, C("ffffff"))
    cv.arc(566, 380, 36, 26, 195, 345, 15, C("8ff0f7"))
    # hopeful open smile + blush
    cv.arc(512, 424, 34, 24, 18, 162, 11, C("ffd9a0"))
    cv.ellipse(420, 438, 27, 15, C("ff9d8a"), alpha=175)
    cv.ellipse(606, 438, 27, 15, C("ff9d8a"), alpha=175)
    # flour smudge on one cheek of the screen, clear of the eyes
    flour_dust(cv, 404, 330, 14, 40, 12, 2, 7, alpha=150)
    # warm rim light on the head's right edge (before the loaf, per skill)
    cv.arc(512, 366, 188, 178, -58, 52, 9, C("ffe3b3"), alpha=150)

    # ---- the loaf: lopsided, sliding right, drooping over the board ----
    # board, tilted down to the right
    cv.poly([(238, 652), (806, 692), (800, 726), (232, 686)], C("b07a45"))
    cv.poly([(238, 652), (806, 692), (804, 706), (236, 666)], C("c98d54"))
    cv.capsule(280, 676, 760, 712, 4, C("96652f"), alpha=140)
    # flour trail where the loaf used to sit
    flour_dust(cv, 330, 648, 66, 9, 26, 3, 11, alpha=210)
    # crust body: tall asymmetric dome leaning right, high left shoulder
    loaf = [(336, 662), (338, 596), (372, 544), (436, 512), (524, 500),
            (612, 512), (688, 544), (734, 596), (748, 662), (706, 690),
            (620, 698), (466, 686), (372, 676)]
    cv.poly(loaf, C("c47f3a"))
    cv.ellipse(540, 586, 208, 92, C("c47f3a"))
    # baked shading: darker base, golden crown, toasted spots
    cv.poly([(336, 662), (748, 662), (706, 690), (620, 698), (466, 686),
             (372, 676)], C("a8662c"))
    cv.ellipse(528, 560, 188, 66, C("dda254"), alpha=165)
    cv.ellipse(478, 536, 122, 42, C("eec27c"), alpha=150)
    for tx, ty, tr in [(420, 606, 26), (640, 622, 30), (540, 634, 22)]:
        cv.ellipse(tx, ty, tr, tr * 0.55, C("9c5c26"), alpha=110)
    # the droop: the right flank sags over the board edge, melting down
    cv.ellipse(742, 652, 58, 62, C("c47f3a"))
    cv.ellipse(746, 682, 50, 44, C("b06f30"))
    cv.ellipse(728, 620, 36, 24, C("dda254"), alpha=170)
    # score slashes: curved cream arcs opening along the crown
    for cx0, cy0 in [(452, 566), (552, 552), (648, 566)]:
        cv.arc(cx0, cy0 + 26, 44, 30, 205, 335, 14, C("f6e3ba"))
        cv.arc(cx0, cy0 + 33, 44, 30, 215, 325, 6, C("a8662c"), alpha=150)
    # two faint steam curls clear of the face: fresh out of the oven
    cv.arc(348, 492, 15, 24, 90, 300, 7, C("fffaf0"), alpha=95)
    cv.arc(716, 498, 14, 22, 240, 80, 7, C("fffaf0"), alpha=85)
    # flour dusting on the crust
    flour_dust(cv, 540, 536, 150, 26, 52, 3, 11, alpha=205)
    flour_dust(cv, 700, 600, 52, 30, 20, 3, 9, alpha=190)
    # hands gripping the board ends, floury fingers
    cv.sphere(292, 678, 34, 30, C("c7d6e2"), C("7e97ab"))
    cv.sphere(736, 700, 34, 30, C("c7d6e2"), C("7e97ab"))
    flour_dust(cv, 292, 670, 24, 16, 14, 2, 7, alpha=220)
    flour_dust(cv, 736, 692, 24, 16, 14, 2, 7, alpha=220)

    # ---- flour motes drifting in the warm light ----
    for _ in range(90):
        x = rng.gauss(430, 250)
        y = rng.gauss(360, 210)
        if 382 < x < 642 and 268 < y < 482:
            continue
        r = rng.uniform(1.6, 4.6)
        cv.ellipse(x, y, r, r, C("fffaf0"), rng.randint(70, 165))
    return cv


def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    px = cv.px
    row = W * 3
    for y in range(1024):
        src = y * 2 * row
        dst = y * 1024 * 3
        for x in range(1024):
            i = src + x * 6
            j = dst + x * 3
            out[j] = (px[i] + px[i + 3] + px[i + row] + px[i + row + 3]) // 4
            out[j + 1] = (px[i + 1] + px[i + 4] + px[i + row + 1] +
                          px[i + row + 4]) // 4
            out[j + 2] = (px[i + 2] + px[i + 5] + px[i + row + 2] +
                          px[i + row + 5]) // 4
    return out


def write_png(rgb, path):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * 1024 * 3:(y + 1) * 1024 * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(downsample(draw()), os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()

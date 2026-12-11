#!/usr/bin/env python3
"""SlideKit ribbon icon generator.

Usage: python tools/icons.py [--sheet out.png]
Writes assets/<Name>-{16,32,80}.png. Requires Pillow.

Visual grammar (keep every icon on these rules):
  NAVY   solid   = the shape(s) the command acts on, in their final state
  dashed outline = where a shape was before / candidate
  ORANGE         = the reference (alignment line, slide edge, measured span)
                   or the direction of motion (arrow)
  LIGHT          = secondary / other shapes
  GREEN          = AI-assisted (small spark in the top-right corner)
  RED            = remove / error
Icons are drawn on a 32-unit canvas. The 16px size is rendered at half the
units with line widths kept at >=1px, so strokes do not blur away.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

NAVY = (31, 56, 100, 255)
ORANGE = (228, 108, 10, 255)
LIGHT = (157, 179, 214, 255)
GREY = (120, 120, 120, 255)
GREEN = (16, 140, 90, 255)
RED = (192, 48, 48, 255)
YELLOW = (255, 214, 102, 255)
WHITE = (255, 255, 255, 255)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
FONT_PATHS = ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNS.ttf"]
JP_FONT_PATHS = ["/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc"]


class Pen:
    """Draw on a 32-unit grid; k = pixels per unit (after supersampling)."""

    def __init__(self, px):
        self.px = px
        self.ss = 8
        self.small = px <= 16
        self.k = px / 32 * self.ss
        self.im = Image.new("RGBA", (px * self.ss, px * self.ss), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def w(self, units):
        # stroke width in supersampled px, never thinner than 1 output px
        return max(self.ss, round(units * self.k))

    def P(self, x, y):
        return (x * self.k, y * self.k)

    def rect(self, x0, y0, x1, y1, fill=NAVY, outline=None, width=2):
        self.d.rectangle([*self.P(x0, y0), x1 * self.k - 1, y1 * self.k - 1], fill=fill,
                         outline=outline, width=self.w(width) if outline else 0)

    def box(self, x0, y0, x1, y1, c=NAVY, width=2):
        self.rect(x0, y0, x1, y1, fill=None, outline=c, width=width)

    def dashed(self, x0, y0, x1, y1, c=GREY):
        seg = 3 if self.px > 16 else 4
        t = 1.5 if self.px > 16 else 2

        def run(a, b, f):
            p = a
            while p < b:
                f(p, min(p + seg, b))
                p += seg * 2
        run(x0, x1, lambda a, b: self.rect(a, y0, b, y0 + t, c))
        run(x0, x1, lambda a, b: self.rect(a, y1 - t, b, y1, c))
        run(y0, y1, lambda a, b: self.rect(x0, a, x0 + t, b, c))
        run(y0, y1, lambda a, b: self.rect(x1 - t, a, x1, b, c))

    def line(self, pts, c=ORANGE, width=2):
        self.d.line([self.P(*p) for p in pts], fill=c, width=self.w(width), joint="curve")

    def poly(self, pts, c=NAVY):
        self.d.polygon([self.P(*p) for p in pts], fill=c)

    def ellipse(self, x0, y0, x1, y1, fill=NAVY, outline=None, width=2):
        self.d.ellipse([*self.P(x0, y0), *self.P(x1, y1)], fill=fill, outline=outline,
                       width=self.w(width) if outline else 0)

    def arrow(self, x0, y0, x1, y1, c=ORANGE, width=2, head=5, both=False):
        a = math.atan2(y1 - y0, x1 - x0)

        def tip(x, y, a):
            return [(x + 1.2 * math.cos(a), y + 1.2 * math.sin(a)),
                    (x - head * math.cos(a - 0.55), y - head * math.sin(a - 0.55)),
                    (x - head * math.cos(a + 0.55), y - head * math.sin(a + 0.55))]
        sx, sy = (x0 + (head - 1) * math.cos(a), y0 + (head - 1) * math.sin(a)) if both else (x0, y0)
        ex, ey = x1 - (head - 1) * math.cos(a), y1 - (head - 1) * math.sin(a)
        self.line([(sx, sy), (ex, ey)], c, width)
        self.poly(tip(x1, y1, a), c)
        if both:
            self.poly(tip(x0, y0, a + math.pi), c)

    def text(self, x, y, s, size, c=NAVY, jp=False, anchor="mm"):
        paths = JP_FONT_PATHS if jp else FONT_PATHS
        for p in paths:
            if os.path.exists(p):
                f = ImageFont.truetype(p, int(size * self.k), index=0 if jp else 1)
                break
        else:
            f = ImageFont.load_default()
        self.d.text(self.P(x, y), s, fill=c, font=f, anchor=anchor)

    def spark(self, c=GREEN, cx=26, cy=6, r=5):
        pts = []
        for i in range(8):
            rr = r if i % 2 == 0 else r * 0.35
            a = math.pi / 4 * i - math.pi / 2
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.poly(pts, c)

    def slide(self, c=ORANGE):
        # slide frame used as a reference (orange = reference)
        self.box(2, 5, 30, 27, c, 2)

    def cross(self, cx, cy, r=4, c=RED):
        self.line([(cx - r, cy - r), (cx + r, cy + r)], c, 2.5)
        self.line([(cx - r, cy + r), (cx + r, cy - r)], c, 2.5)

    def img(self):
        return self.im.resize((self.px, self.px), Image.LANCZOS)


ICONS = {}
MENU_ART = 20  # visible size of menu-item icons (px, inside a 32px image)


def icon(fn):
    ICONS[fn.__name__] = fn
    return fn


def mirror(name, src, axis):
    """Register an icon as the mirror (h/v/rot) of another."""
    def fn(p):
        tmp = Pen(p.px)
        ICONS[src](tmp)
        im = tmp.im
        if axis == "h":
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        elif axis == "v":
            im = im.transpose(Image.FLIP_TOP_BOTTOM)
        elif axis == "cw":
            im = im.transpose(Image.ROTATE_270)
        elif axis == "ccw":
            im = im.transpose(Image.ROTATE_90)
        p.im.alpha_composite(im)
    fn.__name__ = name
    ICONS[name] = fn


# ---------- Align: orange line = the edge everything lines up to ----------
@icon
def AlignLeft(p):
    p.rect(4, 2, 7, 30, ORANGE); p.rect(8, 6, 27, 13); p.rect(8, 18, 19, 25)


mirror("AlignRight", "AlignLeft", "h")


@icon
def AlignTop(p):
    p.rect(2, 4, 30, 7, ORANGE); p.rect(6, 8, 13, 27); p.rect(18, 8, 25, 19)


mirror("AlignBottom", "AlignTop", "v")


@icon
def AlignCenter(p):
    p.rect(14.5, 2, 17.5, 30, ORANGE); p.rect(5, 6, 27, 13); p.rect(10, 18, 22, 25)
    p.rect(14.5, 2, 17.5, 30, ORANGE)


@icon
def AlignMiddle(p):
    p.rect(2, 14.5, 30, 17.5, ORANGE); p.rect(6, 5, 13, 27); p.rect(18, 10, 25, 22)
    p.rect(2, 14.5, 30, 17.5, ORANGE)


# ---------- Slide reference: orange frame = the slide ----------
@icon
def SlideCenterH(p):
    p.slide(); p.rect(15, 5, 17, 27, ORANGE); p.rect(10, 11, 22, 21)
    p.line([(16, 11), (16, 21)], WHITE, 1)


@icon
def SlideCenterV(p):
    p.slide(); p.rect(2, 15, 30, 17, ORANGE); p.rect(10, 10, 22, 22)
    p.line([(10, 16), (22, 16)], WHITE, 1)


@icon
def SnapLeft(p):
    p.slide(); p.small or p.dashed(15, 11, 25, 21); p.rect(4, 11, 13, 21) if not p.small else p.rect(4, 10, 15, 22)


mirror("SnapRight", "SnapLeft", "h")


@icon
def SnapTop(p):
    p.slide(); p.small or p.dashed(11, 14, 21, 25); p.rect(11, 7, 21, 13) if not p.small else p.rect(10, 7, 22, 16)


mirror("SnapBottom", "SnapTop", "v")


# ---------- Distribute / size ----------
@icon
def DistributeH(p):
    for x in (3, 13, 23):
        p.rect(x, 8, x + 6, 24)
    p.rect(9, 15, 13, 17, ORANGE); p.rect(19, 15, 23, 17, ORANGE)
    p.line([(9, 28), (13, 28)], ORANGE, 2); p.line([(19, 28), (23, 28)], ORANGE, 2)


mirror("DistributeV", "DistributeH", "cw")


@icon
def MatchWidth(p):
    p.rect(6, 4, 26, 11); p.rect(6, 15, 26, 22); p.dashed(6, 15, 18, 22, WHITE)
    p.arrow(6, 27.5, 26, 27.5, both=True, head=4)


mirror("MatchHeight", "MatchWidth", "ccw")


@icon
def MatchBoth(p):
    p.rect(3, 3, 15, 15); p.rect(17, 17, 29, 29); p.dashed(17, 17, 24, 24, WHITE)
    p.arrow(9, 21, 9, 29, head=0.1); p.line([(5, 23), (13, 23)], ORANGE, 0)
    p.line([(20, 9), (28, 9)], ORANGE, 2); p.line([(20, 5), (20, 13)], ORANGE, 2); p.line([(28, 5), (28, 13)], ORANGE, 2)
    p.line([(9, 20), (9, 28)], ORANGE, 2); p.line([(5, 20), (13, 20)], ORANGE, 2); p.line([(5, 28), (13, 28)], ORANGE, 2)


@icon
def Scale(p):
    p.dashed(3, 13, 16, 29); p.rect(3, 21, 11, 29); p.box(3, 3, 29, 29, NAVY, 2)
    p.arrow(14, 18, 26, 6)


# ---------- Gap / stretch ----------
@icon
def GapH(p):
    p.rect(2, 8, 10, 24); p.rect(22, 8, 30, 24); p.arrow(12, 16, 20, 16, both=True, head=4)


mirror("GapV", "GapH", "cw")


@icon
def StretchLeft(p):
    p.rect(3, 2, 6, 30, ORANGE); p.rect(18, 7, 28, 14, LIGHT); p.rect(7, 18, 28, 25)
    p.arrow(17, 10.5, 8, 10.5, head=4)


mirror("StretchRight", "StretchLeft", "h")


@icon
def StretchTop(p):
    p.rect(2, 3, 30, 6, ORANGE); p.rect(7, 18, 14, 28, LIGHT); p.rect(18, 7, 25, 28)
    p.arrow(10.5, 17, 10.5, 8, head=4)


mirror("StretchBottom", "StretchTop", "v")


# ---------- Arrange ----------
@icon
def Grid(p):
    for x in (3, 17):
        for y in (3, 17):
            p.rect(x, y, x + 12, y + 12)
    p.line([(16, 1), (16, 31)], ORANGE, 1.5); p.line([(1, 16), (31, 16)], ORANGE, 1.5)


@icon
def Swap(p):
    p.rect(2, 11, 11, 21); p.rect(21, 11, 30, 21, LIGHT)
    p.d.arc([*p.P(8, 3), *p.P(24, 17)], 200, 340, fill=ORANGE, width=p.w(2))
    p.poly([(24.5, 9), (20, 7.5), (23.5, 4)], ORANGE)
    p.d.arc([*p.P(8, 15), *p.P(24, 29)], 20, 160, fill=ORANGE, width=p.w(2))
    p.poly([(7.5, 23), (12, 24.5), (8.5, 28)], ORANGE)


@icon
def Group(p):
    p.rect(7, 7, 16, 16); p.rect(17, 17, 25, 25); p.dashed(3, 3, 29, 29, ORANGE)


@icon
def Ungroup(p):
    p.rect(3, 3, 12, 12); p.rect(20, 20, 29, 29); p.dashed(3, 3, 29, 29, LIGHT)
    p.arrow(13, 13, 18, 18, head=4)


@icon
def CopyPosition(p):
    p.rect(3, 3, 15, 15)
    p.line([(3, 21), (3, 29)], ORANGE, 2.5); p.line([(3, 21), (11, 21)], ORANGE, 2.5)
    p.text(23, 25, "x,y", 9, ORANGE)


@icon
def PastePosition(p):
    p.line([(3, 3), (3, 11)], ORANGE, 2.5); p.line([(3, 3), (11, 3)], ORANGE, 2.5)
    p.dashed(16, 16, 29, 29); p.rect(3, 3, 15, 15)
    p.arrow(27, 27, 17, 17, head=4)


# ---------- Z order: navy = the selected shape ----------
@icon
def BringToFront(p):
    p.rect(3, 3, 15, 15, LIGHT); p.rect(17, 17, 29, 29, LIGHT); p.rect(9, 9, 23, 23)
    p.box(9, 9, 23, 23, WHITE, 1)


@icon
def BringForward(p):
    p.rect(4, 4, 18, 18, LIGHT); p.rect(13, 13, 27, 27); p.box(13, 13, 27, 27, WHITE, 1)
    p.arrow(8, 28, 8, 22, head=4)


@icon
def SendBackward(p):
    p.rect(13, 13, 27, 27); p.rect(4, 4, 18, 18, LIGHT); p.box(4, 4, 18, 18, WHITE, 1)
    p.arrow(24, 4, 24, 10, head=4)


@icon
def SendToBack(p):
    p.rect(9, 9, 23, 23); p.rect(3, 3, 15, 15, LIGHT); p.rect(17, 17, 29, 29, LIGHT)
    p.box(3, 3, 15, 15, WHITE, 1); p.box(17, 17, 29, 29, WHITE, 1)


# ---------- Select neighbour: dashed = current, navy = newly selected ----------
@icon
def SelectNextRight(p):
    p.small or p.dashed(2, 9, 12, 23, NAVY); p.rect(20, 9, 30, 23); p.arrow(2 if p.small else 9, 16, 18, 16, head=6 if p.small else 4, width=3 if p.small else 2)


mirror("SelectNextLeft", "SelectNextRight", "h")
mirror("SelectNextDown", "SelectNextRight", "cw")
mirror("SelectNextUp", "SelectNextRight", "ccw")


# ---------- Style ----------
@icon
def PickStyle(p):
    # eyedropper
    p.line([(6, 26), (18, 14)], NAVY, 3); p.ellipse(16, 6, 26, 16)
    p.rect(3, 26, 7, 30, ORANGE)


@icon
def ApplyStyle(p):
    # paint roller
    p.rect(4, 3, 26, 11); p.line([(26, 7), (29, 7), (29, 15), (15, 15), (15, 19)], NAVY, 2)
    p.rect(13, 19, 17, 30); p.rect(4, 3, 26, 5, ORANGE)


@icon
def Transparency(p):
    p.ellipse(3, 7, 21, 25); p.ellipse(11, 7, 29, 25, (228, 108, 10, 140))


@icon
def SelectSameFill(p):
    p.rect(3, 3, 14, 14, ORANGE); p.rect(18, 18, 29, 29, ORANGE); p.box(18, 3, 29, 14, LIGHT, 2); p.box(3, 18, 14, 29, LIGHT, 2)
    p.dashed(1, 1, 16, 16, NAVY); p.dashed(16, 16, 31, 31, NAVY)


@icon
def SelectSameSize(p):
    p.rect(3, 3, 14, 14); p.rect(18, 18, 29, 29); p.rect(19, 5, 27, 11, LIGHT); p.rect(5, 21, 10, 27, LIGHT)
    p.dashed(1, 1, 16, 16, ORANGE); p.dashed(16, 16, 31, 31, ORANGE)


@icon
def FontReplace(p):
    p.text(10, 13, "A", 15, LIGHT); p.text(23, 22, "A", 18, NAVY); p.arrow(6, 24, 13, 24, head=4)


# ---------- Insert ----------
@icon
def InsertHarvey(p):
    p.ellipse(3, 3, 29, 29, WHITE, NAVY, 2.5)
    p.d.pieslice([*p.P(3, 3), *p.P(29, 29)], -90, 90, fill=NAVY)


@icon
def InsertChevron(p):
    for i, c in enumerate((NAVY, NAVY, ORANGE)):
        x = 1 + i * 10
        p.poly([(x, 9), (x + 8, 9), (x + 12, 16), (x + 8, 23), (x, 23), (x + 4, 16)], c)


@icon
def InsertSticky(p):
    p.poly([(4, 4), (28, 4), (28, 20), (20, 28), (4, 28)], YELLOW)
    p.poly([(20, 28), (20, 20), (28, 20)], (214, 170, 60, 255))
    p.line([(8, 11), (22, 11)], NAVY, 2); p.line([(8, 17), (18, 17)], NAVY, 2)


@icon
def AgendaInsert(p):
    for i, y in enumerate((6, 15, 24)):
        p.text(5, y, str(i + 1), 9, NAVY)
        p.line([(11, y), (28, y)], NAVY, 3)


@icon
def AgendaPerChapter(p):
    for i, y in enumerate((6, 15, 24)):
        c = ORANGE if i == 1 else LIGHT
        p.text(5, y, str(i + 1), 9, c)
        p.line([(11, y), (28, y)], c, 3)


@icon
def DeltaArrow(p):
    p.rect(3, 18, 10, 29, LIGHT); p.rect(22, 8, 29, 29)
    p.arrow(6.5, 14, 23, 3, head=4); p.text(14, 22, "+", 12, ORANGE)


@icon
def InsertTracker(p):
    p.slide(NAVY)
    for i, x in enumerate((7, 14, 21)):
        p.rect(x, 9, x + 5, 12, ORANGE if i == 1 else LIGHT)
    p.line([(7, 18), (24, 18)], NAVY, 2); p.line([(7, 22), (18, 22)], NAVY, 2)


@icon
def InsertTable(p):
    p.box(3, 4, 29, 28, NAVY, 2); p.rect(3, 4, 29, 11)
    p.line([(3, 19.5), (29, 19.5)], NAVY, 1.5); p.line([(12, 11), (12, 28)], NAVY, 1.5); p.line([(20.5, 11), (20.5, 28)], NAVY, 1.5)


@icon
def ChartStudio(p):
    p.rect(4, 18, 10, 28); p.rect(13, 10, 19, 28); p.rect(22, 4, 28, 28, ORANGE)
    p.line([(2, 29), (30, 29)], NAVY, 1.5)


# ---------- Tools ----------
@icon
def Palette(p):
    p.box(2, 5, 30, 27, NAVY, 2.5); p.line([(7, 11), (12, 16), (7, 21)], ORANGE, 2.5)
    p.line([(15, 21), (25, 21)], NAVY, 2.5)


@icon
def Cheatsheet(p):
    p.box(2, 8, 30, 25, NAVY, 2)
    for x in (6, 11, 16, 21):
        p.rect(x, 12, x + 3, 15)
    p.rect(9, 19, 23, 21, ORANGE)


@icon
def Pane(p):
    p.box(2, 4, 30, 28, NAVY, 2); p.rect(19, 4, 30, 28)
    p.text(24.5, 16, "?", 11, WHITE)


@icon
def RenameSeq(p):
    for y, s in ((6, "1"), (16, "2"), (26, "3")):
        p.rect(3, y - 3.5, 20, y + 3.5, LIGHT)
        p.text(26, y, s, 9, ORANGE)


@icon
def DeckCheck(p):
    p.box(2, 5, 30, 27, NAVY, 2); p.line([(8, 16), (14, 22), (25, 10)], GREEN, 3.5)


@icon
def RemoveDuplicates(p):
    p.rect(3, 3, 17, 17, LIGHT); p.rect(9, 9, 23, 23); p.cross(24, 24, 5)


@icon
def DeleteStickies(p):
    p.poly([(3, 3), (21, 3), (21, 15), (15, 21), (3, 21)], YELLOW)
    p.cross(24, 24, 5)


@icon
def DecimalToggle(p):
    p.text(9, 12, "1.5", 10, NAVY); p.text(23, 25, "1,5", 10, NAVY)
    p.arrow(9, 19, 15, 25, head=3.5); p.arrow(23, 13, 17, 7, head=3.5)


@icon
def Settings(p):
    cx, cy = 16, 16
    pts = []
    for i in range(16):
        r = 13 if i % 2 == 0 else 10
        a = math.pi * 2 * i / 16
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    p.poly(pts); p.ellipse(11, 11, 21, 21, WHITE)


@icon
def More(p):
    for x in (6, 16, 26):
        p.ellipse(x - 3, 13, x + 3, 19)


@icon
def App(p):
    p.rect(1, 1, 31, 31, NAVY)
    p.rect(6, 6, 9, 26, ORANGE); p.rect(11, 9, 26, 14, WHITE); p.rect(11, 18, 21, 23, WHITE)


# ---------- AI: green spark top-right ----------
@icon
def AIRewrite(p):
    for y, w in ((8, 18), (15, 22), (22, 14)):
        p.line([(3, y), (3 + w, y)], NAVY, 3)
    p.spark()


@icon
def AIBullets(p):
    for y in (8, 16, 24):
        p.ellipse(2, y - 2, 6, y + 2); p.line([(9, y), (21, y)], NAVY, 3)
    p.spark()


@icon
def AITitle(p):
    p.rect(3, 6, 21, 11); p.line([(3, 18), (24, 18)], LIGHT, 2.5); p.line([(3, 24), (19, 24)], LIGHT, 2.5)
    p.spark()


@icon
def AITranslate(p):
    p.text(9, 12, "A", 13, NAVY); p.text(21, 23, "あ", 12, NAVY, jp=True)
    p.spark(cx=26, cy=6, r=4.5)


# ================= Excel =================
@icon
def XCycleFontColor(p):
    p.text(16, 13, "A", 19, NAVY)
    p.rect(3, 24, 11, 29, ORANGE); p.rect(12, 24, 20, 29, (40, 90, 200, 255)); p.rect(21, 24, 29, 29, GREEN)


@icon
def XCycleFill(p):
    p.poly([(16, 3), (27, 13), (16, 23), (5, 13)], WHITE); p.line([(16, 3), (27, 13), (16, 23), (5, 13), (16, 3)], NAVY, 2)
    p.poly([(7, 13), (25, 13), (16, 21.5)], YELLOW)
    p.rect(3, 25, 29, 29, ORANGE)


@icon
def XCycleBorder(p):
    p.box(3, 3, 29, 29, LIGHT, 1.5); p.line([(16, 3), (16, 29)], LIGHT, 1.5); p.line([(3, 16), (29, 16)], LIGHT, 1.5)
    p.line([(3, 29), (29, 29)], NAVY, 3.5); p.line([(3, 3), (29, 3)], NAVY, 3.5)


@icon
def XCycleAlign(p):
    for y, x0, x1 in ((6, 4, 28), (12, 9, 23), (18, 4, 28), (24, 9, 23)):
        p.line([(x0, y), (x1, y)], NAVY, 2.5)


@icon
def XCenterAcross(p):
    p.box(2, 8, 30, 24, NAVY, 2); p.line([(16, 8), (16, 24)], LIGHT, 1.5)
    p.text(16, 16, "ab", 10, ORANGE)


@icon
def XHeaderStyle(p):
    p.rect(3, 4, 29, 12); p.rect(3, 12, 29, 14, ORANGE); p.box(3, 4, 29, 28, NAVY, 2)
    p.line([(3, 21), (29, 21)], LIGHT, 1.5)


@icon
def XFontUnify(p):
    p.text(8, 12, "Aa", 10, LIGHT); p.text(24, 12, "Aa", 12, LIGHT)
    p.arrow(16, 17, 16, 21, head=3)
    p.text(16, 26.5, "Aa  Aa", 7.5, NAVY)


@icon
def XIndentUp(p):
    for y in (6, 13, 20, 27):
        p.line([(13, y), (29, y)], NAVY, 2.5)
    p.poly([(3, 11), (10, 16.5), (3, 22)], ORANGE)


@icon
def XIndentDown(p):
    for y in (6, 13, 20, 27):
        p.line([(13, y), (29, y)], NAVY, 2.5)
    p.poly([(10, 11), (3, 16.5), (10, 22)], ORANGE)


@icon
def XCycleNumber(p):
    p.text(16, 16, "#,0", 13, NAVY)
    p.d.arc([*p.P(3, 24), *p.P(29, 34)], 200, 340, fill=ORANGE, width=p.w(2))


@icon
def XCycleDate(p):
    p.box(3, 5, 29, 29, NAVY, 2); p.rect(3, 5, 29, 11); p.rect(9, 2, 11, 8, ORANGE); p.rect(21, 2, 23, 8, ORANGE)
    p.text(16, 20.5, "31", 10, NAVY)


@icon
def XDecimalUp(p):
    p.text(13, 18, ".00", 12, NAVY); p.arrow(27, 26, 27, 6, head=4)


@icon
def XDecimalDown(p):
    p.text(13, 18, ".0", 12, NAVY); p.arrow(27, 6, 27, 26, head=4)


@icon
def XScaleK(p):
    p.text(10, 16, "1k", 12, NAVY); p.text(25, 9, "000", 6, LIGHT); p.line([(19, 9), (31, 9)], RED, 1.5)


@icon
def XAutofit(p):
    p.rect(3, 3, 5, 29, NAVY); p.rect(27, 3, 29, 29, NAVY); p.arrow(7, 16, 25, 16, both=True, head=5)


@icon
def XTrim(p):
    p.box(2, 9, 30, 23, NAVY, 2); p.text(16, 16, "ab", 10, NAVY)
    p.rect(4, 12, 8, 20, ORANGE); p.rect(24, 12, 28, 20, ORANGE)


@icon
def XToValues(p):
    p.text(9, 10, "fx", 11, LIGHT); p.arrow(9, 17, 19, 25, head=4); p.text(24, 24, "1", 13, NAVY)


@icon
def XTextToNumber(p):
    p.text(9, 10, "\"1\"", 10, LIGHT); p.arrow(9, 17, 19, 25, head=4); p.text(24, 24, "1", 13, NAVY)


@icon
def XFillDown(p):
    p.rect(4, 3, 20, 10); p.dashed(4, 12, 20, 19, NAVY); p.dashed(4, 21, 20, 28, NAVY)
    p.arrow(26, 5, 26, 28, head=4)


@icon
def XWrapIfError(p):
    p.text(16, 16, "(!)", 15, NAVY); p.rect(14.5, 9, 17.5, 18, ORANGE)


@icon
def XToggleAbsolute(p):
    p.text(16, 13, "$A$1", 9.5, NAVY)
    p.d.arc([*p.P(5, 18), *p.P(27, 30)], 20, 160, fill=ORANGE, width=p.w(2))
    p.poly([(5, 22), (9.5, 23), (6.5, 27)], ORANGE)


@icon
def XCase(p):
    p.text(10, 16, "A", 15, NAVY); p.text(23, 18, "a", 13, ORANGE)


@icon
def XTracePrecedents(p):
    p.rect(3, 3, 11, 11, ORANGE); p.box(19, 19, 29, 29, NAVY, 2.5); p.arrow(11, 11, 19, 19, head=0.1)
    p.arrow(17, 17, 7, 7, head=5)


@icon
def XTraceDependents(p):
    p.box(3, 3, 13, 13, NAVY, 2.5); p.rect(21, 21, 29, 29, ORANGE); p.arrow(15, 15, 25, 25, head=5)


@icon
def XHighlightFormulas(p):
    for i, (x, y) in enumerate(((3, 3), (17, 3), (3, 17), (17, 17))):
        p.rect(x, y, x + 12, y + 12, (255, 236, 179, 255) if i in (0, 3) else (214, 228, 247, 255))
    p.text(9, 9, "fx", 7, NAVY); p.text(23, 23, "fx", 7, NAVY); p.text(23, 9, "1", 8, NAVY); p.text(9, 23, "1", 8, NAVY)


@icon
def XFindErrors(p):
    p.poly([(16, 3), (30, 28), (2, 28)], RED); p.rect(14.5, 11, 17.5, 20, WHITE); p.rect(14.5, 22, 17.5, 25, WHITE)


@icon
def XInconsistent(p):
    for y in (5, 12, 19, 26):
        p.rect(3, y - 2.5, 20, y + 2.5, RED if y == 19 else LIGHT)
    p.cross(26, 19, 3)


@icon
def XFindHardcodes(p):
    p.text(16, 16, "=A+5", 9.5, NAVY); p.ellipse(19, 8, 30, 24, None, ORANGE, 2)


@icon
def XSheetNext(p):
    p.rect(3, 22, 13, 28, LIGHT); p.rect(15, 22, 25, 28); p.arrow(6, 12, 26, 12, head=6)


mirror("XSheetPrev", "XSheetNext", "h")


@icon
def XSheetIndex(p):
    p.box(3, 3, 29, 29, NAVY, 2)
    for y in (10, 16, 22):
        p.rect(7, y - 1, 9, y + 1, ORANGE); p.line([(12, y), (25, y)], NAVY, 2)


@icon
def XResetView(p):
    p.box(3, 3, 29, 29, LIGHT, 1.5); p.rect(3, 3, 14, 12, ORANGE); p.text(8.5, 7.5, "A1", 6.5, WHITE)
    p.arrow(25, 25, 16, 16, head=5)


@icon
def XGridlines(p):
    for v in (3, 11.5, 20.5, 29):
        p.line([(v, 3), (v, 29)], NAVY, 1.5); p.line([(3, v), (29, v)], NAVY, 1.5)
    p.line([(4, 28), (28, 4)], ORANGE, 2.5)


@icon
def XFreeze(p):
    p.box(3, 3, 29, 29, LIGHT, 1.5); p.rect(3, 3, 29, 10, (214, 228, 247, 255)); p.rect(3, 3, 10, 29, (214, 228, 247, 255))
    p.line([(10, 3), (10, 29)], ORANGE, 2.5); p.line([(3, 10), (29, 10)], ORANGE, 2.5)


@icon
def XGroupRows(p):
    p.line([(6, 4), (6, 24)], NAVY, 2.5); p.line([(6, 24), (10, 24)], NAVY, 2.5)
    p.box(2, 25, 10, 31, NAVY, 1.5); p.text(6, 28, "−", 7, NAVY)
    for y in (6, 12, 18):
        p.line([(14, y), (29, y)], LIGHT, 3)


@icon
def XUngroupRows(p):
    for y in (6, 12, 18, 24):
        p.line([(14, y), (29, y)], LIGHT, 3)
    p.line([(6, 4), (6, 24)], NAVY, 2.5); p.cross(6, 14, 4)


@icon
def XPalette(p):
    Palette(p)


@icon
def XCheatsheet(p):
    Cheatsheet(p)


@icon
def XPane(p):
    Pane(p)


@icon
def XAIExplain(p):
    p.text(12, 18, "fx", 14, NAVY); p.spark()


@icon
def XAISummary(p):
    p.box(3, 8, 23, 28, NAVY, 2); p.line([(3, 14.5), (23, 14.5)], NAVY, 1.5); p.line([(3, 21), (23, 21)], NAVY, 1.5); p.line([(11, 8), (11, 28)], NAVY, 1.5)
    p.spark()


# ================= Extras (2026-12) =================
@icon
def TableTidy(p):
    p.box(3, 4, 29, 28, NAVY, 2); p.rect(3, 4, 29, 10)
    p.line([(12, 10), (12, 28)], NAVY, 1.5); p.line([(20.5, 10), (20.5, 28)], NAVY, 1.5)
    p.line([(3, 22), (29, 22)], ORANGE, 2.5)


@icon
def NumberUnits(p):
    p.text(10, 11, "000", 8, LIGHT); p.line([(3, 11), (17, 11)], RED, 1.5)
    p.arrow(10, 17, 10, 24, head=3.5); p.text(23, 22, "百万", 8.5, NAVY, jp=True)


@icon
def CagrArrow(p):
    p.rect(4, 20, 10, 29, LIGHT); p.rect(22, 11, 28, 29)
    p.line([(7, 15), (7, 6), (25, 6)], NAVY, 1.5); p.arrow(25, 6, 25, 9, head=3.5)
    p.text(16, 13, "%", 9, ORANGE)


@icon
def MatrixLayout(p):
    for x in (3, 12.5, 22):
        for y in (4, 13.5, 23):
            p.rect(x, y, x + 7, y + 6.5)
    p.line([(1, 30.5), (31, 30.5)], ORANGE, 1.5)


@icon
def ConnectArrow(p):
    p.rect(2, 3, 12, 11); p.rect(20, 21, 30, 29)
    p.line([(7, 11), (7, 25), (16, 25)], ORANGE, 2); p.arrow(14, 25, 19, 25, head=4)


@icon
def OverflowCheck(p):
    p.box(2, 5, 24, 27, NAVY, 2); p.rect(15, 13, 30, 22, ORANGE)


@icon
def TitleOutline(p):
    for i, y in enumerate((5, 13, 21)):
        p.rect(3, y, 9, y + 5, ORANGE if i == 1 else NAVY); p.line([(12, y + 2.5), (29, y + 2.5)], NAVY, 2.5)
    p.spark(cx=26, cy=27, r=4)


@icon
def SourceUnify(p):
    p.box(3, 3, 29, 29, NAVY, 2); p.line([(7, 24), (19, 24)], ORANGE, 2.5); p.text(9, 13, "出典", 7.5, NAVY, jp=True)


@icon
def PageMarkCheck(p):
    p.box(3, 3, 29, 29, NAVY, 2); p.rect(20, 21, 27, 27, ORANGE); p.text(23.5, 24, "1", 6, WHITE)
    p.line([(7, 24), (15, 24)], LIGHT, 2)


@icon
def MasterCheck(p):
    p.box(3, 3, 29, 29, NAVY, 2); p.rect(6, 6, 26, 10, LIGHT); p.rect(18, 20, 28, 28, ORANGE); p.text(23, 24, "✓", 7, WHITE)


@icon
def MasterAutoToggle(p):
    p.box(3, 3, 29, 29, NAVY, 2); p.rect(6, 6, 26, 10, LIGHT); p.text(16, 21, "A", 10, ORANGE)


@icon
def SelectSameType(p):
    p.text(9, 9, "T", 10, NAVY); p.text(23, 9, "T", 10, NAVY)
    p.dashed(2, 2, 16, 16, ORANGE); p.dashed(16, 2, 30, 16, ORANGE); p.rect(6, 20, 26, 28, LIGHT)


@icon
def SelectionInfo(p):
    p.dashed(3, 3, 19, 19, NAVY); p.rect(6, 6, 16, 16)
    p.text(24, 25, "i", 12, ORANGE)


@icon
def SystemDiagram(p):
    p.rect(2, 3, 13, 7); p.box(2, 3, 13, 13, NAVY, 1.5); p.rect(19, 3, 30, 7); p.box(19, 3, 30, 13, NAVY, 1.5)
    p.ellipse(9, 19, 23, 23, WHITE, LIGHT, 1.5); p.rect(9, 21, 23, 27, WHITE); p.line([(9, 21), (9, 27)], LIGHT, 1.5); p.line([(23, 21), (23, 27)], LIGHT, 1.5)
    p.d.arc([*p.P(9, 25), *p.P(23, 29)], 0, 180, fill=LIGHT, width=p.w(1.5))
    p.arrow(13, 8, 18, 8, head=3); p.spark(cx=27, cy=25, r=4)


def render(name, px):
    p = Pen(px if px != 16 else 32)  # draw 16 at 32-grid then downsample with bolder strokes
    if px == 16:
        p = Pen(16)
        p.k = 16 / 32 * p.ss
    ICONS[name](p)
    return p.img()


def main(argv):
    os.makedirs(ASSETS, exist_ok=True)
    names = sorted(ICONS)
    for n in names:
        for px in (16, 32, 80):
            render(n, px).save(os.path.join(ASSETS, f"{n}-{px}.png"))
        # menu-item art: Mac draws menu icons at the 80 slot's pixel size, so
        # shrink the 32px art to MENU_ART px inside a transparent 32px canvas
        m = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        art = render(n, 80).resize((MENU_ART, MENU_ART), Image.LANCZOS)
        o = (32 - MENU_ART) // 2
        m.alpha_composite(art, (o, o))
        m.save(os.path.join(ASSETS, f"{n}-m.png"))
    if "--sheet" in argv:
        out = argv[argv.index("--sheet") + 1]
        cols, cw, ch = 10, 150, 96
        sheet = Image.new("RGB", (cols * cw, ((len(names) + cols - 1) // cols) * ch), "white")
        dd = ImageDraw.Draw(sheet)
        for i, n in enumerate(names):
            x, y = (i % cols) * cw, (i // cols) * ch
            for px, ox in ((32, 40), (16, 90)):
                im = Image.open(os.path.join(ASSETS, f"{n}-{px}.png"))
                sheet.paste(im, (x + ox, y + 8), im)
            big = Image.open(os.path.join(ASSETS, f"{n}-16.png")).resize((32, 32), Image.NEAREST)
            sheet.paste(big, (x + 110, y + 8), big)
            dd.text((x + 4, y + 70), n[:22], fill="black")
        sheet.save(out)
    print(f"{len(names)} icons x 3 sizes")


if __name__ == "__main__":
    main(sys.argv[1:])

#!/usr/bin/env python3
"""Render an architecture-diagram spec (JSON) to a pptx slide using a design system.

Usage: python render.py spec.json out.pptx [--design design.json]

Prototype of SlideKit's "AI → system diagram" feature. The AI only writes the
spec (what systems exist, what they contain, what connects to what, and a coarse
zone/col/row placement). Every color, size, font, shape and coordinate comes
from design.json + the layout rules here, so any input looks the same.
The same rules will later be ported to taskpane.js (Office.js).
"""
import json
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))


class Deck:
    def __init__(self, ds):
        self.ds = ds
        self.prs = Presentation()
        self.prs.slide_width = Pt(ds["slide"]["width_pt"])
        self.prs.slide_height = Pt(ds["slide"]["height_pt"])
        self.slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.sh = self.slide.shapes

    def c(self, token):
        v = self.ds["color"].get(token, token)
        return RGBColor.from_string(v)

    def text(self, shape, s, size, color="text", bold=False, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
        tf = shape.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
            setattr(tf, side, Pt(2))
        lines = s.split("\n")
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = line
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.name = self.ds["font"]
            r.font.color.rgb = self.c(color)
            rPr = r._r.get_or_add_rPr()
            ea = etree.SubElement(rPr, qn("a:ea"))
            ea.set("typeface", self.ds["font"])

    def box(self, x, y, w, h, fill=None, line="border", lw=0.75, shape=MSO_SHAPE.RECTANGLE, dash=False):
        s = self.sh.add_shape(shape, Pt(x), Pt(y), Pt(w), Pt(h))
        s.shadow.inherit = False
        if fill:
            s.fill.solid(); s.fill.fore_color.rgb = self.c(fill)
        else:
            s.fill.background()
        if line:
            s.line.color.rgb = self.c(line); s.line.width = Pt(lw)
            if dash:
                s.line.dash_style = 4  # MSO_LINE.DASH
        else:
            s.line.fill.background()
        return s

    def label(self, x, y, w, h, s, size, color="text", bold=False, align=PP_ALIGN.CENTER):
        t = self.sh.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
        self.text(t, s, size, color, bold, align)
        return t

    def poly_arrow(self, pts, color, dash):
        fb = self.sh.build_freeform(Pt(pts[0][0]), Pt(pts[0][1]), scale=1.0)
        fb.add_line_segments([(Pt(x), Pt(y)) for x, y in pts[1:]], close=False)
        s = fb.convert_to_shape()
        s.fill.background(); s.shadow.inherit = False
        s.line.color.rgb = RGBColor.from_string(color); s.line.width = Pt(1.5)
        if dash:
            s.line.dash_style = 4
        tail = etree.SubElement(s.line._get_or_add_ln(), qn("a:tailEnd"))
        tail.set("type", "triangle")
        return s

    def arrow(self, x0, y0, x1, y1, color, dash):
        ln = self.sh.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x0), Pt(y0), Pt(x1), Pt(y1))
        ln.line.color.rgb = RGBColor.from_string(color)
        ln.line.width = Pt(1.5)
        if dash:
            ln.line.dash_style = 4
        lnx = ln.line._get_or_add_ln()
        tail = etree.SubElement(lnx, qn("a:tailEnd"))
        tail.set("type", "triangle")
        return ln


def item_height(ds, kind):
    return ds["size"]["item_h"]


def system_size(ds, sysd, width):
    z = ds["size"]
    cols = sysd.get("item_cols", 1)
    n = len(sysd.get("items", []))
    rows = (n + cols - 1) // cols
    h = z["header_h"] + z["desc_h"] + z["pad"] + rows * (z["item_h"] + z["item_gap"]) + z["pad"] - z["item_gap"]
    return width, max(h, z["header_h"] + z["desc_h"] + 2 * z["pad"])


def layout(ds, spec):
    """Return {system_id: (x, y, w, h)} and zone rects. Pure function of spec + design."""
    sl, z = ds["slide"], ds["size"]
    left, top = sl["margin_pt"], sl["top_pt"]
    right = sl["width_pt"] - sl["margin_pt"]
    bottom = sl["height_pt"] - sl["margin_pt"] + 10
    zones = spec["zones"]
    total_cols = sum(zn["cols"] for zn in zones)
    zone_gap = 12
    usable = right - left - zone_gap * (len(zones) - 1)
    col_w = (usable - z["col_gap"] * (total_cols - len(zones)) - 2 * z["pad"] * len(zones)) / total_cols
    zrect, boxes = {}, {}
    x = left
    for zn in zones:
        w = zn["cols"] * col_w + (zn["cols"] - 1) * z["col_gap"] + 2 * z["pad"]
        zrect[zn["id"]] = (x, top, w, bottom - top)
        x += w + zone_gap
    # stack systems per (zone, col) in row order
    cells = {}
    for s in spec["systems"]:
        cells.setdefault((s["zone"], s["col"]), []).append(s)
    for (zid, col), lst in cells.items():
        zx, zy, zw, zh = zrect[zid]
        cx = zx + z["pad"] + col * (col_w + z["col_gap"])
        cy = zy + 20
        for s in sorted(lst, key=lambda s: s["row"]):
            w, h = system_size(ds, s, col_w)
            boxes[s["id"]] = (cx, cy, w, h)
            cy += h + z["row_gap"]
    return zrect, boxes, col_w


def draw_system(d, s, rect):
    ds, z = d.ds, d.ds["size"]
    x, y, w, h = rect
    d.box(x, y, w, h, fill="white", line="border")
    st = ds["status"][s["status"]]
    bw = z["badge_w"] + (6 if s["status"] == "current" else 0)
    hd = d.box(x, y, w, z["header_h"], fill="header", line=None)
    room = w - bw - 14
    ts = max(7, min(z["title_pt"], room / max(1, len(s["name"]) * 0.95)))
    d.text(hd, " " + s["name"], ts, "white", True, PP_ALIGN.LEFT)
    hd.text_frame.word_wrap = False
    b = d.box(x + w - bw - 4, y + (z["header_h"] - z["badge_h"]) / 2, bw, z["badge_h"], fill="white", line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    d.text(b, st["label"], z["small_pt"] - 1, "header", True)
    d.label(x + 4, y + z["header_h"] + 1, w - 8, z["desc_h"], s.get("desc", ""), z["small_pt"], "subtext", False, PP_ALIGN.LEFT)
    cols = s.get("item_cols", 1)
    iw = (w - 2 * z["pad"] - (cols - 1) * z["item_gap"]) / cols
    iy0 = y + z["header_h"] + z["desc_h"] + z["pad"]
    for i, (kind, name) in enumerate(s.get("items", [])):
        r, c = divmod(i, cols)
        ix = x + z["pad"] + c * (iw + z["item_gap"])
        iy = iy0 + r * (z["item_h"] + z["item_gap"])
        spec = ds["item"][kind]
        if spec["shape"] == "can":
            sh = d.box(ix, iy, iw, z["item_h"], fill="white", line="data", lw=1.25, shape=MSO_SHAPE.CAN, dash=spec.get("dash", False))
            try:
                sh.adjustments[0] = 0.18
            except IndexError:
                pass
            d.text(sh, name, z["body_pt"])
        elif spec["shape"] == "text":
            d.label(ix, iy, iw, z["item_h"], name, z["small_pt"], "subtext")
        else:
            sh = d.box(ix, iy, iw, z["item_h"], fill="white", line="text", lw=0.75)
            d.text(sh, ("⚙ " if spec.get("gear") else "") + name, z["body_pt"])


def edge_points(a, b):
    """Straight orthogonal arrow between the facing edges of two rects."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if ax + aw <= bx or bx + bw <= ax:  # side by side -> horizontal
        y = (max(ay, by) + min(ay + ah, by + bh)) / 2
        if max(ay, by) > min(ay + ah, by + bh):  # no vertical overlap
            y = (ay + ah / 2 + by + bh / 2) / 2
        return (ax + aw, y, bx, y) if ax < bx else (ax, y, bx + bw, y)
    x = (max(ax, bx) + min(ax + aw, bx + bw)) / 2
    return (x, ay + ah, x, by) if ay < by else (x, ay, x, by + bh)


def crosses(r, x0, y0, x1, y1):
    x, y, w, h = r
    if y0 == y1:
        return y < y0 < y + h and min(x0, x1) < x + w and max(x0, x1) > x
    return x < x0 < x + w and min(y0, y1) < y + h and max(y0, y1) > y


def draw_links(d, spec, boxes):
    ds, z = d.ds, d.ds["size"]
    seen, pair_count, lane_used = {}, {}, {}
    for l in spec.get("links", []):
        kk = tuple(sorted((l["from"], l["to"])))
        pair_count[kk] = pair_count.get(kk, 0) + 1
    for ln in spec.get("links", []):
        a, b = boxes[ln["from"]], boxes[ln["to"]]
        x0, y0, x1, y1 = edge_points(a, b)
        blockers = [r for sid, r in boxes.items() if sid not in (ln["from"], ln["to"]) and crosses(r, x0, y0, x1, y1)]
        if blockers and y0 == y1:
            # go over the blockers: up from the source top, across, down into the target top
            lane = min(r[1] for r in blockers) - 8 - 10 * lane_used.get("top", 0)
            lane_used["top"] = lane_used.get("top", 0) + 1
            sx = a[0] + a[2] * 0.7; tx = b[0] + b[2] * 0.3
            color = ds["link"][ln["via"]]["color"]; dash = ds["line"][ln["line"]]["dash"]
            d.poly_arrow([(sx, a[1]), (sx, lane), (tx, lane), (tx, b[1])], color, dash)
            if ln.get("label"):
                d.label((sx + tx) / 2 - 80, lane - 12, 160, 11, ln["label"], z["small_pt"], "subtext")
            continue
        key = tuple(sorted((ln["from"], ln["to"])))
        k = seen.get(key, 0); seen[key] = k + 1
        n_same = pair_count[key]
        off = (k - (n_same - 1) / 2) * 24
        if y0 == y1:
            y0 += off; y1 += off
        else:
            x0 += off; x1 += off
        color = ds["link"][ln["via"]]["color"]
        d.arrow(x0, y0, x1, y1, color, ds["line"][ln["line"]]["dash"])
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        nums = ln.get("num", [])
        lab = ln.get("label", "")
        if y0 == y1:
            if lab:
                d.label(mx - 60, my - 13, 120, 11, lab, z["small_pt"], "subtext")
            nx, ny = mx - len(nums) * (z["num_d"] + 2) / 2, my + 2
        else:
            if lab:
                d.label(mx + 4 + len(nums) * (z["num_d"] + 2), my - 6, 70, 11, lab, z["small_pt"], "subtext", align=PP_ALIGN.LEFT)
            nx, ny = mx + 4, my - z["num_d"] / 2
        for i, n in enumerate(nums):
            c = d.box(nx + i * (z["num_d"] + 2), ny, z["num_d"], z["num_d"], fill="accent", line=None, shape=MSO_SHAPE.OVAL)
            d.text(c, str(n), z["small_pt"] - 1, "white", True)


def draw_legend(d, spec, rect):
    ds, z = d.ds, d.ds["size"]
    x, y, w, h = rect
    d.box(x, y, w, h, fill="white", line="border")
    d.label(x + 4, y + 2, 40, 12, "凡例", z["small_pt"], "header", True, PP_ALIGN.LEFT)
    rows = []
    rows.append(("sys", "システム"))
    used_items = {k for s in spec["systems"] for k, _ in s.get("items", [])} - {"note"}
    rows += [("item:" + k, ds["item"][k]["label"]) for k in ds["item"] if k in used_items]
    used_via = []
    for l in spec["links"]:
        if l["via"] not in used_via:
            used_via.append(l["via"])
    rows += [("via:" + v, ds["link"][v]["label"]) for v in used_via]
    rows += [("line:request", ds["line"]["request"]["label"]), ("line:response", ds["line"]["response"]["label"])]
    if any(l.get("num") for l in spec["links"]):
        rows.append(("num", "番号＝業務の流れの順"))
    half = (len(rows) + 1) // 2
    for i, (k, lab) in enumerate(rows):
        col, r = divmod(i, half)
        cx = x + 8 + col * w / 2
        cy = y + 16 + r * 12
        if k == "sys":
            d.box(cx, cy + 1, 24, 8, fill="header", line=None)
        elif k.startswith("item:"):
            it = ds["item"][k[5:]]
            if it["shape"] == "can":
                d.box(cx, cy, 24, 10, fill="white", line="data", lw=1, shape=MSO_SHAPE.CAN, dash=it.get("dash", False))
            else:
                d.box(cx, cy + 1, 24, 8, fill="white", line="text")
        elif k.startswith("via:"):
            d.arrow(cx, cy + 5, cx + 24, cy + 5, ds["link"][k[4:]]["color"], False)
        elif k.startswith("line:"):
            d.arrow(cx, cy + 5, cx + 24, cy + 5, "404040", ds["line"][k[5:]]["dash"])
        else:
            c = d.box(cx + 7, cy, 10, 10, fill="accent", line=None, shape=MSO_SHAPE.OVAL)
            d.text(c, "n", 6, "white", True)
        d.label(cx + 28, cy - 1, w / 2 - 40, 12, lab, z["small_pt"], "text", False, PP_ALIGN.LEFT)


def render(spec, ds, out):
    d = Deck(ds)
    sl = ds["slide"]
    d.label(sl["margin_pt"], 18, 600, 34, spec.get("title", ""), 24, "header", True, PP_ALIGN.LEFT)
    ln = d.sh.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(sl["margin_pt"]), Pt(58), Pt(sl["width_pt"]), Pt(58))
    ln.line.color.rgb = d.c("accent"); ln.line.width = Pt(1)
    d.label(sl["margin_pt"], 64, sl["width_pt"] - 2 * sl["margin_pt"], 30, spec.get("message", ""), 16, "text", False, PP_ALIGN.LEFT)
    zrect, boxes, col_w = layout(ds, spec)
    for zn in spec["zones"]:
        x, y, w, h = zrect[zn["id"]]
        d.box(x, y, w, h, fill="zone_" + zn["kind"], line=None)
        d.label(x + 4, y + 2, 120, 14, zn["label"], ds["size"]["small_pt"] + 1, "subtext", True, PP_ALIGN.LEFT)
    for s in spec["systems"]:
        draw_system(d, s, boxes[s["id"]])
    draw_links(d, spec, boxes)
    if spec.get("legend"):
        # put the legend in the lowest free spot of the last zone
        lz = spec["zones"][-1]["id"]
        x, y, w, h = zrect[lz]
        used = max([by + bh for (bx, by, bw, bh) in [boxes[s["id"]] for s in spec["systems"] if s["zone"] == lz and s["col"] >= spec["zones"][-1]["cols"] - 2]] + [y])
        lh = 16 + 12 * ((len(spec["links"]) and 6) or 4)
        d_y = max(used + 10, y + h - lh - 6)
        draw_legend(d, spec, (x + w - 2 * col_w - 30, d_y, 2 * col_w + 22, y + h - d_y - 6))
    d.prs.save(out)


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    design = os.path.join(HERE, "design.json")
    pf = argv[argv.index("--preview-font") + 1] if "--preview-font" in argv else None
    if "--design" in argv:
        design = argv[argv.index("--design") + 1]
    spec = json.load(open(argv[0], encoding="utf-8"))
    ds = json.load(open(design, encoding="utf-8"))
    if pf:
        ds["font"] = pf
    render(spec, ds, argv[1])
    print("wrote", argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

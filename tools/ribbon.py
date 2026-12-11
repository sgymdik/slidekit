#!/usr/bin/env python3
"""Fold the ribbon into large buttons + labeled menus, then rebuild the zips.

Usage: python3 tools/ribbon.py
Rule: a control whose keytip is a single digit (1-9) stays a big button.
Every other control keytip "<L><n>" moves into one menu per group whose keytip
is <L>; the item keytip is <n>. So the keys stay the same: ⌥ → Y → A → 2.
Menu items get their label without the keytip prefix (the menu shows text).
Idempotent: groups that already have a menu are left alone.
"""
import json
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://sgymdik.github.io/slidekit/assets/"
MENU_ICON = {  # icon of the menu button = the most typical command of that group
    "G_pAlign": "AlignRight", "G_pSlide": "SlideCenterH", "G_pSize": "MatchWidth",
    "G_pStretch": "GapH", "G_pArrange": "Grid", "G_pNav": "BringToFront",
    "G_pStyle": "PickStyle", "G_pInsert": "InsertHarvey", "G_pTools": "RenameSeq",
    "G_pAI": "AIRewrite", "G_xFormat": "XCycleAlign", "G_xNumber": "XCycleDate",
    "G_xCells": "XTrim", "G_xAudit": "XTracePrecedents", "G_xSheet": "XSheetNext",
    "G_xTools": "XAIExplain",
}

FLAT = {"G_pAlign", "G_pSlide", "G_pSize", "G_pStretch"}  # all buttons on the ribbon, one click each


def icons(name):
    return [{"size": s, "url": f"{BASE}{name}-{s}.png"} for s in (16, 32, 80)]


def fold(path):
    m = json.load(open(path, encoding="utf-8"))
    changed = 0
    for rb in m["extensions"][0]["ribbons"]:
        for tab in rb["tabs"]:
            for g in tab["groups"]:
                if g["id"] in FLAT or any(c["type"] == "menu" for c in g["controls"]):
                    continue
                keep, folded, letter = [], [], None
                for c in g["controls"]:
                    k = c.get("keytip", "")
                    mt = re.fullmatch(r"([A-Z])([0-9])", k)
                    if not mt:
                        keep.append(c)
                        continue
                    letter = letter or mt.group(1)
                    assert mt.group(1) == letter, (g["id"], k)
                    item = {kk: v for kk, v in c.items() if kk != "type"}
                    item["type"] = "menuItem"
                    item["label"] = re.sub(rf"^{k} ", "", c["label"])
                    item["keytip"] = mt.group(2)
                    # Mac draws menu items at the 80px image size; use the 32px art there
                    item["icons"] = [dict(i, url=re.sub(r"-(32|80)\.png$", "-m.png", i["url"])) for i in c["icons"]]
                    folded.append(item)
                if not folded:
                    continue
                titles = "・".join(i["label"] for i in folded)
                menu = {
                    "id": "M_" + g["id"][2:],
                    "type": "menu",
                    "label": f"{letter} {g['label']} ▾",
                    "icons": icons(MENU_ICON.get(g["id"], "More")),
                    "supertip": {"title": g["label"], "description": f"{titles}　⌥ → Y → {letter} → 番号"},
                    "keytip": letter,
                    "items": folded,
                }
                g["controls"] = keep + [menu]
                changed += 1
    json.dump(m, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return changed


def rezip(kind):
    zp = os.path.join(ROOT, f"package-{kind}.zip")
    with zipfile.ZipFile(zp) as z:
        others = {n: z.read(n) for n in z.namelist() if n != "manifest.json"}
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in others.items():
            z.writestr(n, b)
        z.write(os.path.join(ROOT, f"manifest-{kind}.json"), "manifest.json")


if __name__ == "__main__":
    for kind in ("ppt", "xl"):
        n = fold(os.path.join(ROOT, f"manifest-{kind}.json"))
        rezip(kind)
        print(kind, "groups folded:", n)

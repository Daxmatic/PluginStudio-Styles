#!/usr/bin/env python3
"""export_library.py - turn the style library (make_skin.py + styles_extra.py) into "My Components" for Plugin Studio.

For every style it writes eight saved components (component.json + assets/), in the format ComponentStore reads:
    Knob, Bipolar Knob, Menu Knob, Fader, Toggle, 2-way, 3-way and 4-way buttons
and, for the coming per-page "Styles" feature, a style folder with the page background and the colours:
    Styles/<id>/style.json, background.png

Component names read "<Style title> - <Kind>", so the library groups by style. Folder names are stable (uuid5 of the
name), so running again updates the same components instead of adding copies.

    python3 tools/export_library.py                 # write to <project>/library/
    python3 tools/export_library.py --install       # also copy into ~/Library/Application Support/Plugin Studio/
    python3 tools/export_library.py --only aurora,tr808

Needs build/params.json (build the plugin once). Inserting a component in the app binds it to the next free
parameter; use the Inspector to change it. All text is 30 px or more and contrast is checked exactly as in make_skin.py.
"""

import argparse
import copy
import json
import re
import shutil
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_skin as MS   # noqa: E402

NAMESPACE = uuid.UUID("6f1c2d3e-0a5b-4c7d-9e8f-123456789abc")

# kind label, component, the plugin parameter that fits it (its choices drive the captions)
KINDS = [
    ("Knob", "knobUni", "Cutoff"),
    ("Bipolar Knob", "knobBi", "Env Amt"),
    ("Menu Knob", "knobUniMenu", "Mode"),
    ("Fader", "faderUni", "Volume"),
    ("Toggle", "toggle", "Filt On"),
    ("2-way Buttons", "radio2", "Voices"),
    ("3-way Buttons", "radio3", "Dist Type"),
    ("4-way Buttons", "radio4", "Osc1 Wave"),
]
ORIGIN = (0, 0)   # the first slot of a page is at SLOT_X[0], SLOT_Y[0]


def entry_children(G, tab):
    """The list of entries in a tab built by Builder.tab()."""
    for k, v in tab:
        if k == "componentDefinition":
            for k2, v2 in v:
                if k2 == "componentsData":
                    return v2
    raise SystemExit("export_library: unexpected tab layout")


def shift(G, entry, dx, dy):
    """Move an entry's bounds so the group starts at 0 0."""
    for k, v in entry:
        if k == "bounds":
            for i, (bk, bv) in enumerate(v):
                if bk == "bounds":
                    x, y, w, h = (int(float(n)) for n in bv.split())
                    v[i] = ("bounds", "%d %d %d %d" % (x - dx, y - dy, w, h))


def definitions_for(G, builder, style, comp):
    """The shared definitions one component needs: itself and its full-screen overlay."""
    sid = style["id"]
    base = comp[:-4] if comp.endswith("Menu") else comp
    overlay = ("menu overlay" if comp.endswith("Menu") else "knob overlay bipolar" if base == "knobBi" else "knob overlay")
    bg = MS.argb(style["bg"])
    if overlay == "menu overlay":
        node = G.overlay_component("MenuOverlay", G.menu_overlay_data(), bg)
    else:
        node = G.overlay_component("KnobOverlay", G.knob_overlay_data(overlay.endswith("bipolar")), bg)
    return [("%s %s" % (sid, comp), builder.make_component(style, comp)), ("%s %s" % (sid, overlay), node)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sdk")
    ap.add_argument("--params", default=str(MS.PROJECT / "build" / "params.json"))
    ap.add_argument("--out", default=str(MS.PROJECT / "library"))
    ap.add_argument("--only", help="comma separated style ids (default: all)")
    ap.add_argument("--install", action="store_true", help="also copy into ~/Library/Application Support/Plugin Studio/")
    args = ap.parse_args(argv)

    G, tools = MS.load_sdk(args.sdk)
    styles = MS.make_styles()
    ids = args.only.split(",") if args.only else list(styles)
    for sid in ids:
        if sid not in styles:
            sys.exit("unknown style %r; styles: %s" % (sid, ", ".join(styles)))
    params = G.load_params(args.params)
    byname = {p.name: p for p in params}

    out = Path(args.out)
    comp_root, style_root = out / "Components", out / "Styles"
    work = out / ".work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    problems = []
    written = 0

    for sid in ids:
        style = styles[sid]
        builder = MS.Builder(G, tools, params, styles, work)
        assets_dir = work / sid
        assets_dir.mkdir()
        MS.write_assets(style, assets_dir)
        MS.Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(assets_dir / "hit_area.png")

        problems += []
        for label, comp, pname in KINDS:
            p = copy.copy(byname[pname])
            if comp == "radio4":
                p.choices = ["Sin", "Tri", "Sqr", "Pul"]   # short sample captions that fit every style; rebind to your own
            builder.byindex[p.index] = p
            page = dict(name="X", style=sid, slots=[dict(kind="param", param=p.index, comp=comp)])
            tab, _q = builder.tab(page, 0)
            entries = entry_children(G, tab)
            sx, sy = G.SLOT_X[0], G.SLOT_Y[0]
            for e in entries:
                shift(G, e, sx, sy)
            defs = definitions_for(G, builder, style, comp)

            name = "%s - %s" % (style["title"], label)
            cid = str(uuid.uuid5(NAMESPACE, name))
            folder = comp_root / cid
            if folder.exists():
                shutil.rmtree(folder)
            (folder / "assets").mkdir(parents=True)

            entries_txt = [G.dump_json(e, 8) for e in entries]
            defs_txt = ["{\n            \"key\": %s,\n            \"value\": %s\n        }" % (json.dumps(k), G.dump_json(v, 12))
                        for k, v in defs]
            blob = "\n".join(entries_txt + defs_txt)
            images = sorted(set(re.findall(r'"([^"]+\.png)"', blob)))
            table = {}
            for img in images:
                src = assets_dir / img
                if not src.exists():
                    problems.append("%s: missing picture %s" % (name, img))
                    continue
                shutil.copyfile(src, folder / "assets" / img)
                table[img] = "assets/" + img

            def fix(text):
                text = text.replace('"%s"' % p.handle, '"Parameter 0"')
                for img, rel in table.items():
                    text = text.replace('"%s"' % img, '"%s"' % rel)
                return text

            strings = []
            if p.is_discrete:
                strings = ['{\n            "key": "Parameter 0",\n            "value": %s\n        }' % json.dumps(list(p.choices))]
            doc = ("{\n    \"version\": 1,\n    \"name\": %s,\n    \"source\": \"Style library\",\n    \"width\": %d.0,\n    \"height\": %d.0,\n"
                   "    \"parameters\": [\n        \"Parameter 0\"\n    ],\n    \"replacementStrings\": [%s],\n"
                   "    \"definitions\": [\n        %s\n    ],\n    \"entries\": [\n        %s\n    ]\n}\n") % (
                json.dumps(name), MS.SLOT_W, MS.SLOT_H, ",\n        ".join(strings),
                ",\n        ".join(fix(t) for t in defs_txt), ",\n        ".join(fix(t) for t in entries_txt))
            (folder / "component.json").write_text(doc, encoding="utf-8")
            written += 1

        problems += builder.problems
        # the style folder for per-page styling
        sdir = style_root / sid
        if sdir.exists():
            shutil.rmtree(sdir)
        sdir.mkdir(parents=True)
        shutil.copyfile(assets_dir / ("%s-bg.png" % sid), sdir / "background.png")
        meta = {"version": 1, "id": sid, "title": style["title"], "tab": style["tab"], "background": style["bg"],
                "card": style["card"], "name": style["name"], "value": style["value"], "heading": style["head"],
                "focus": style["focus"], "font": style["font"], "knobSide": style["knob_side"], "fader": style["fader"]}
        (sdir / "style.json").write_text(json.dumps(meta, indent=4) + "\n", encoding="utf-8")

    shutil.rmtree(work, ignore_errors=True)
    if problems:
        print("export_library: %d problem(s):" % len(problems))
        for q in problems:
            print("  -", q)
        return 1
    print("export_library: %d components for %d styles in %s" % (written, len(ids), out))

    if args.install:
        dest = Path("~/Library/Application Support/Plugin Studio").expanduser()
        for sub in ("Components", "Styles"):
            (dest / sub).mkdir(parents=True, exist_ok=True)
            for item in (out / sub).iterdir():
                target = dest / sub / item.name
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target)
        print("installed into", dest, "(reopen the Library in the app, or relaunch it)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

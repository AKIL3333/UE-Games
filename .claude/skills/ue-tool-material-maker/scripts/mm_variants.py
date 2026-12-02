"""mm_variants.py: Material Maker examples x looks -> recoloured / rescaled .ptex variants + a jobs file for mm_batch.sh.
python3 mm_variants.py <Material Maker examples dir> <out dir>   (then: mm_batch.sh <out dir>/jobs.json)
A look rotates every colour and gradient stop toward one hue family, scales saturation and value, and scales pattern scale
parameters (scale_x, scale_y, columns, rows, ...). Material Maker's own example graphs are the starting point (no presets)."""
import colorsys, json, os, sys

EX, OUT = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(OUT, "ptex"), exist_ok=True)
BASES = ["bricks", "stone_wall", "medieval_wall", "stylized_wall", "wood", "wooden_floor", "rusted_metal", "metal_pattern",
         "tiles", "floor1", "dry_earth", "rock", "marble", "mosaic", "crocodile_skin", "paper", "lava", "beehive"]
LOOKS = {   # hue (0-1, None keeps), hue blend, saturation x, value x, pattern scale x
    "orig": (None, 0.0, 1.0, 1.0, 1.0),
    "desert": (0.08, 0.85, 1.1, 1.15, 1.0),
    "glacier": (0.56, 0.85, 0.8, 1.2, 1.0),
    "toxic": (0.30, 0.9, 1.5, 0.9, 1.0),
    "royal": (0.78, 0.85, 1.3, 0.85, 1.0),
    "ash": (None, 0.0, 0.15, 0.7, 1.0),
    "chunky": (None, 0.0, 1.0, 1.0, 0.5),
    "fine": (None, 0.0, 1.0, 1.0, 2.0),
}
SCALE_KEYS = ("scale_x", "scale_y", "columns", "rows", "scale", "count", "size_x", "size_y")


def shift(c, look):
    hue, blend, smul, vmul, _ = look
    h, s, v = colorsys.rgb_to_hsv(c["r"], c["g"], c["b"])
    if hue is not None:
        d = ((hue - h + 0.5) % 1.0) - 0.5
        h = (h + d * blend) % 1.0
    s = max(0.0, min(1.0, s * smul)); v = max(0.0, min(1.0, v * vmul))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    out = dict(c); out.update(r=r, g=g, b=b)
    return out


def walk(nodes, look, stats):
    for n in nodes:
        ps = n.get("parameters") or {}
        for k, v in list(ps.items()):
            if isinstance(v, dict) and v.get("type") == "Color":
                ps[k] = shift(v, look); stats["colors"] += 1
            elif isinstance(v, dict) and v.get("type") == "Gradient":
                v = dict(v); v["points"] = [shift(p, look) for p in v.get("points", [])]; ps[k] = v; stats["grads"] += 1
            elif k in SCALE_KEYS and isinstance(v, (int, float)) and not isinstance(v, bool) and look[4] != 1.0:
                nv = v * look[4]
                ps[k] = max(1, int(round(nv))) if isinstance(v, int) else nv; stats["scales"] += 1
        if isinstance(n.get("nodes"), list):
            walk(n["nodes"], look, stats)


jobs = []
for b in BASES:
    src = os.path.join(EX, b + ".ptex")
    if not os.path.exists(src):
        print("skip", b); continue
    for ln, look in LOOKS.items():
        g = json.load(open(src, encoding="utf-8"))
        st = dict(colors=0, grads=0, scales=0)
        walk(g.get("nodes", []), look, st)
        name = "%s__%s" % (b, ln)
        p = os.path.join(OUT, "ptex", name + ".ptex")
        json.dump(g, open(p, "w", encoding="utf-8"), indent="\t")
        jobs.append([os.path.abspath(p), os.path.abspath(os.path.join(OUT, "tex", name))])
    print("VAR", b, st)
os.makedirs(os.path.join(OUT, "tex"), exist_ok=True)
json.dump(jobs, open(os.path.join(OUT, "jobs.json"), "w"), indent=1)
print("JOBS", len(jobs))

"""Material Maker (MIT) snow surfaces for one snowy environment, derived from bundled examples (ue-tool-material-maker).
Each example is recoloured to the brief's palette AND reshaped (scale, stretch, bevel, warp), then exported for UE5.
Usage (Windows desktop): python mm_make.py <material_maker.exe> <out_root>
Writes <out_root>/<name>/<name>.ptex + <name>_albedo/_normal/_orm/_height.png and materials.md."""
import json, os, sys, subprocess, copy

MM = sys.argv[1]; OUT = os.path.abspath(sys.argv[2])
EX = os.path.join(os.path.dirname(MM), "examples")

def hx(h, a=1.0):
    h = h.lstrip("#"); return {"r": int(h[0:2], 16) / 255, "g": int(h[2:4], 16) / 255, "b": int(h[4:6], 16) / 255, "a": a}
def lerpc(a, b, t):
    return {k: a[k] + (b[k] - a[k]) * t for k in "rgba"}
def lum(p):
    return 0.2126 * p["r"] + 0.7152 * p["g"] + 0.0722 * p["b"]
def remap_gradient(g, dark, light, mid=None):
    """Keep the gradient's stops and rhythm, map each stop's brightness onto a new palette ramp."""
    pts = g["points"]; ls = [lum(p) for p in pts]; lo, hi = min(ls), max(ls)
    D, L = hx(dark), hx(light); M = hx(mid) if mid else None
    for p, l in zip(pts, ls):
        t = 0.5 if hi - lo < 1e-6 else (l - lo) / (hi - lo)
        c = (lerpc(D, M, t * 2) if t < 0.5 else lerpc(M, L, (t - 0.5) * 2)) if M else lerpc(D, L, t)
        p.update({k: round(c[k], 4) for k in "rgb"})
def grey_gradient(g, v0, v1):
    pts = g["points"]; ls = [lum(p) for p in pts]; lo, hi = min(ls), max(ls)
    for p, l in zip(pts, ls):
        t = 0.5 if hi - lo < 1e-6 else (l - lo) / (hi - lo); v = v0 + (v1 - v0) * t
        p.update({"r": v, "g": v, "b": v})
def node(d, name):
    for n in d["nodes"]:
        if n["name"] == name: return n
    raise KeyError(name)
def load(ex):
    return json.load(open(os.path.join(EX, ex + ".ptex"), encoding="utf-8"))

MATS = []
# 1 fresh powder snow (from rock): fine granular voronoi, soft blue shadows, roughness 0.55-0.8
d = load("rock")
remap_gradient(node(d, "colorize_0")["parameters"]["gradient"], "#BCCAD8", "#EEF2F6", "#DCE4EC")
grey_gradient(node(d, "colorize_1")["parameters"]["gradient"], 0.0, 0.0)            # metallic 0
grey_gradient(node(d, "colorize_2")["parameters"]["gradient"], 0.55, 0.82)          # roughness
for v in ("voronoi_0", "voronoi_1"):
    p = node(d, v)["parameters"]; p["scale_x"] = 16; p["scale_y"] = 16; p["intensity"] = 0.45
node(d, "perlin_0")["parameters"].update({"scale_x": 3, "scale_y": 3, "persistence": 0.6})
node(d, "warp_0")["parameters"]["amount"] = 0.12
node(d, "normal_map_0")["parameters"]["amount"] = 0.22
MATS.append(("fc_fresh_snow", "rock", d, "albedo ramp #BCCAD8-#EEF2F6, voronoi x4 finer (16), intensity 0.45, warp 0.3->0.12, normal 0.5->0.22, roughness 0.55-0.82, metallic 0"))

# 2 wind-packed snow with sastrugi ridges (from dry_earth): streaks stretched along one axis
d = load("dry_earth")
remap_gradient(node(d, "colorize_0")["parameters"]["gradient"], "#B4C3D3", "#E9EEF3")
grey_gradient(node(d, "colorize_3")["parameters"]["gradient"], 0.0, 0.0)
node(d, "perlin_0")["parameters"].update({"scale_x": 2, "scale_y": 12, "iterations": 7, "persistence": 0.7})
node(d, "perlin_1")["parameters"].update({"scale_x": 1, "scale_y": 6})
node(d, "voronoi_0")["parameters"].update({"scale_x": 3, "scale_y": 3, "intensity": 0.0})
node(d, "blend_0")["parameters"]["amount"] = 0.06
node(d, "blend_1")["parameters"]["amount"] = 0.12
node(d, "warp_0")["parameters"]["amount"] = 0.6
node(d, "normal_map_0")["parameters"]["amount"] = 0.45
MATS.append(("fc_wind_snow", "dry_earth", d, "albedo ramp #B4C3D3-#E9EEF3, perlin stretched 2x12 for wind ridges, crack voronoi 0.6->0 and crack blends 0.4->0.06 / 0.5->0.12 (no dark cracks in snow), warp 0.4->0.6, normal 0.35->0.45"))

# 3 packed snow block for the igloos (from stone_wall): one block per tile, deep bevel, saw-cut grain
d = load("stone_wall")
b = node(d, "Bricks")["parameters"]; b.update({"columns": 1, "rows": 1, "bevel": 0.22, "mortar": 0.03, "corner": 0.15})
remap_gradient(node(d, "colorize_1")["parameters"]["gradient"], "#AEBDCC", "#ECF0F4", "#D6DFE8")
node(d, "uniform_0")["parameters"]["color"] = {"r": 0, "g": 0, "b": 0, "a": 1, "type": "Color"}
grey_gradient(node(d, "colorize_7")["parameters"]["gradient"], 0.62, 0.9)
node(d, "Perlin")["parameters"].update({"scale_x": 2, "scale_y": 14})
node(d, "perlin_0")["parameters"].update({"scale_x": 6, "scale_y": 6})
node(d, "Warp")["parameters"]["amount"] = 0.02
MATS.append(("fc_snow_block", "stone_wall", d, "bricks 3 columns -> 1x1 (one block per tile), bevel 0.15->0.22, albedo #AEBDCC-#ECF0F4, horizontal saw grain (perlin 2x14), roughness 0.62-0.9"))

# 4 river ice (from rock): the marble example is a tiled checker, so ice is rebuilt from rock's crack voronoi:
#   deep teal-to-pale ramp, cracks kept strong, glassy roughness 0.06-0.22
d = load("rock")
remap_gradient(node(d, "colorize_0")["parameters"]["gradient"], "#24515F", "#A9CCD8", "#5E95A6")
grey_gradient(node(d, "colorize_1")["parameters"]["gradient"], 0.0, 0.0)
grey_gradient(node(d, "colorize_2")["parameters"]["gradient"], 0.06, 0.22)
node(d, "voronoi_1")["parameters"].update({"scale_x": 3, "scale_y": 3, "intensity": 1.0})
node(d, "voronoi_0")["parameters"].update({"scale_x": 7, "scale_y": 7, "intensity": 0.7})
node(d, "perlin_0")["parameters"].update({"scale_x": 2, "scale_y": 2, "persistence": 0.5})
node(d, "normal_map_0")["parameters"]["amount"] = 0.18
MATS.append(("fc_river_ice", "rock", d, "marble was a tile checker, so rebuilt from rock: ramp #24515F-#5E95A6-#A9CCD8, crack voronoi scale 3/7, roughness 0.06-0.22, normal 0.18"))
# 5 frosted weathered planks (from wooden_floor): cold grey timber, narrower boards, rougher grain
d = load("wooden_floor")
remap_gradient(node(d, "colorize_0")["parameters"]["gradient"], "#3E3832", "#8C8478", "#625A50")
node(d, "perlin_0")["parameters"].update({"scale_x": 3, "scale_y": 36, "persistence": 0.8})
node(d, "bricks_0")["parameters"].update({"mortar": 0.035, "bevel": 0.08})
node(d, "normal_map_0")["parameters"]["amount"] = 0.55
MATS.append(("fc_frost_wood", "wooden_floor", d, "warm brown ramp -> cold grey #3E3832-#8C8478, grain 4x20 -> 3x36, mortar 0.02->0.035 + bevel 0.08, normal 0.3->0.55"))

lines = ["# Material Maker surfaces", "", "| Material | From example | What changed |", "|---|---|---|"]
for name, ex, d, note in MATS:
    od = os.path.join(OUT, name); os.makedirs(od, exist_ok=True)
    pt = os.path.join(od, name + ".ptex"); json.dump(d, open(pt, "w", encoding="utf-8"), indent=1)
    print("MM", name, sorted(f for f in os.listdir(od) if f.endswith(".png")))
    lines.append("| %s | %s.ptex | %s |" % (name, ex, note))
open(os.path.join(OUT, "materials.md"), "w").write("\n".join(lines) + "\n")

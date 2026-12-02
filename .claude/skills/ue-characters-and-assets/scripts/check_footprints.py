#!/usr/bin/env python3
"""Footprint audit of everything placed on a set, in plan space: walls, posts, columns, benches, bins, ropes, signs, people's
spots. Any two that interpenetrate by more than the margin are listed. Run it every time the plan is built and fail the build
on any overlap: props placed by hand-typed spots run into each other (velvet ropes through bins, benches inside columns, a
column's base on a parapet's line, banner poles inside a wall, a pot inside a watering can), and no other check compares props
with props.

    python3 check_footprints.py <shapes.json> [--margin 0.03] [--list 40] [--draw top.png]

shapes.json (the game's plan writes it, from the same numbers the game and the kit builders read):
  {"shapes": [
     {"name": "bin_3",    "group": "bin",    "circle":  [x, y, r]},
     {"name": "bench_1",  "group": "bench",  "box":     [cx, cy, half_length, half_width, yaw_deg]},
     {"name": "rope_a",   "group": "rope",   "segment": [x0, y0, x1, y1, half_width]},
     {"name": "wall_7",   "group": "wall",   "poly":    [[x, y], [x, y], ...]},          (convex, any winding)
     ... ],
   "allow": [["pedestal", "wall", 0.14]],         optional: group pairs allowed to overlap up to a depth (a designed joint)
   "margin": 0.03}
Optional per shape: "z": [z_bottom, z_top] (two shapes that both have one are tested only when the ranges meet: a balcony over a
bench; a shape without "z" is tested against everything), and
"piece": an id shared by the parts of one object (they are not tested against each other).
Depth is the smallest push that separates the two (separating axes; circles are 24-gons, within 1 % of the radius).
--draw writes a top view: groups coloured, overlaps outlined in red (a plan map to check the layout by eye).
Exit 1 on any overlap over the margin. Pure Python; --draw needs pillow.
"""
import argparse, json, math, sys


def poly_of(s):
    if "circle" in s:
        x, y, r = s["circle"]; return [(x + r * math.cos(2 * math.pi * k / 24), y + r * math.sin(2 * math.pi * k / 24)) for k in range(24)]
    if "box" in s:
        cx, cy, hl, hw, yaw = s["box"]; c, sn = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        return [(cx + c * a - sn * b, cy + sn * a + c * b) for a, b in ((hl, hw), (-hl, hw), (-hl, -hw), (hl, -hw))]
    if "segment" in s:
        x0, y0, x1, y1, hw = s["segment"]; L = math.hypot(x1 - x0, y1 - y0) or 1e-9
        return poly_of({"box": [(x0 + x1) / 2, (y0 + y1) / 2, L / 2, hw, math.degrees(math.atan2(y1 - y0, x1 - x0))]})
    return [tuple(p) for p in s["poly"]]


def depth(P, Q):
    """smallest separating push between two convex polygons (0 when they do not touch)"""
    best = float("inf")
    for poly in (P, Q):
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = by - ay, ax - bx; ln = math.hypot(nx, ny)
            if ln < 1e-12: continue
            nx, ny = nx / ln, ny / ln
            p = [x * nx + y * ny for x, y in P]; q = [x * nx + y * ny for x, y in Q]
            o = min(max(p) - min(q), max(q) - min(p))      # the push along this axis (not the overlap's length: one may contain the other)
            if o <= 0: return 0.0
            best = min(best, o)
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("shapes"); ap.add_argument("--margin", type=float); ap.add_argument("--list", type=int, default=40); ap.add_argument("--draw")
    a = ap.parse_args()
    J = json.load(open(a.shapes)); S = J["shapes"]; margin = a.margin if a.margin is not None else J.get("margin", 0.03)
    allow = {}
    for g1, g2, d in J.get("allow", []): allow[(g1, g2)] = allow[(g2, g1)] = d
    polys = [poly_of(s) for s in S]
    bb = [(min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)) for p in polys]
    hits = []
    for i in range(len(S)):
        for j in range(i + 1, len(S)):
            if bb[i][0] > bb[j][2] or bb[j][0] > bb[i][2] or bb[i][1] > bb[j][3] or bb[j][1] > bb[i][3]: continue
            si, sj = S[i], S[j]
            if si.get("piece") is not None and si.get("piece") == sj.get("piece"): continue
            if "z" in si and "z" in sj and (si["z"][1] <= sj["z"][0] or sj["z"][1] <= si["z"][0]): continue
            d = depth(polys[i], polys[j])
            if d > margin + allow.get((si.get("group"), sj.get("group")), 0.0): hits.append((d, i, j))
    hits.sort(reverse=True)
    groups = {}
    for d, i, j in hits:
        k = tuple(sorted((S[i].get("group", "?"), S[j].get("group", "?")))); groups[k] = groups.get(k, 0) + 1
    for d, i, j in hits[:a.list]:
        cx = sum(x for x, _ in polys[i]) / len(polys[i]); cy = sum(y for _, y in polys[i]) / len(polys[i])
        print(f"  {d * 100:6.1f} cm  {S[i].get('name', i)} x {S[j].get('name', j)}  at ({cx:.2f}, {cy:.2f})")
    print(f"FOOTPRINT_OVERLAPS {len(hits)} over {margin * 100:.0f} cm among {len(S)} shapes; by group pair {dict(groups)}")
    if a.draw:
        from PIL import Image, ImageDraw
        x0 = min(b[0] for b in bb) - 1; y0 = min(b[1] for b in bb) - 1; x1 = max(b[2] for b in bb) + 1; y1 = max(b[3] for b in bb) + 1
        sc = 2000 / max(x1 - x0, y1 - y0); W, H = int((x1 - x0) * sc), int((y1 - y0) * sc)
        im = Image.new("RGB", (W, H), (32, 36, 40)); dr = ImageDraw.Draw(im)
        px = lambda x, y: ((x - x0) * sc, (y1 - y) * sc)
        names = sorted(set(s.get("group", "?") for s in S)); col = {}
        for k, g in enumerate(names):
            h = (k * 0.618034) % 1.0; col[g] = tuple(int(255 * (0.55 + 0.4 * math.cos(2 * math.pi * (h + o)))) for o in (0, 1 / 3, 2 / 3))
        for s, p in zip(S, polys): dr.polygon([px(*q) for q in p], fill=col[s.get("group", "?")])
        for d, i, j in hits:
            for k in (i, j): dr.polygon([px(*q) for q in polys[k]], outline=(255, 30, 30), width=3)
        for k, g in enumerate(names): dr.rectangle([10, 10 + 18 * k, 24, 24 + 18 * k], fill=col[g]); dr.text((30, 10 + 18 * k), g, fill=(230, 230, 230))
        im.save(a.draw); print("drew", a.draw, W, "x", H)
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()

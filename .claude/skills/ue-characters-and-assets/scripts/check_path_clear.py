#!/usr/bin/env python3
"""A character's whole path against the set AS DRAWN, not the rules' shapes: every frame where its body crosses a drawn
triangle. The rules collide with the plan's boxes and the kit is built "where the boxes are", but nothing compares the two:
a parapet drawn solid across the rules' opening (the hero walked through a wall), wall runs whose end caps stood square in
the lane, drapes flaring into an exit route (a ball "merging" into the set twice in one take).

    python3 check_path_clear.py <path.txt> <glb file | dir> ... (--sphere R | --box HX,HY,HZ) [--lift Z] [--tol 0.015]
                                [--tag NAME] [--scale 1.0] [--frame zup] [--prefix SM_]

<path.txt>: one sample per line, "t x y z" (spaces or commas), from the game or a headless sim run on the film's seed.
With --tag, lines of a log are read instead: any line holding NAME and "t=<s>" and "p=<x>,<y>,<z>". --scale converts the
path's units to metres (0.01 for Unreal cm). The path must be in the GLBs' frame after --frame (zup: Blender's frame).
Body: --sphere R is a ball of radius R centred --lift above the path point (a rolling ball, a head); --box HX,HY,HZ is an
upright box of those half sizes centred --lift above the feet (a walking body: e.g. 0.21,0.21,0.70 with --lift 0.75).
--tol is how deep a sphere may graze before it counts. Hits are grouped into events (runs under 0.2 s apart) and printed worst
first with the mesh/material they hit; exit 1 on any. Rerun it after every kit change and every bot or route change.
Needs numpy; gltf_tris.py beside this file.
"""
import argparse, os, re, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gltf_tris  # noqa: E402


def closest_on_tris(p, A, B, C):
    """closest point on each triangle to p (Ericson, Real-Time Collision Detection 5.1.5), vectorized"""
    ab, ac, ap = B - A, C - A, p - A
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - B; d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - C; d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-18, 1e-18, va + vb + vc)
    v = vb / den; w = vc / den
    out = A + ab * v[:, None] + ac * w[:, None]                                   # inside the face
    def put(mask, val):
        nonlocal out; out = np.where(mask[:, None], val, out)
    e_bc = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0)
    put(e_bc, B + (C - B) * ((d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1, (d4 - d3) + (d5 - d6)))[:, None])
    e_ac = (vb <= 0) & (d2 >= 0) & (d6 <= 0); put(e_ac, A + ac * (d2 / np.where(d2 - d6 == 0, 1, d2 - d6))[:, None])
    e_ab = (vc <= 0) & (d1 >= 0) & (d3 <= 0); put(e_ab, A + ab * (d1 / np.where(d1 - d3 == 0, 1, d1 - d3))[:, None])
    put((d6 >= 0) & (d5 <= d6), C); put((d3 >= 0) & (d4 <= d3), B); put((d1 <= 0) & (d2 <= 0), A)
    return out


def tri_box(tris, c, h):
    """separating-axis test of many triangles against one axis-aligned box (centre c, half sizes h): True where they intersect"""
    v = tris - c; e = [v[:, 1] - v[:, 0], v[:, 2] - v[:, 1], v[:, 0] - v[:, 2]]; hit = np.ones(len(v), bool)
    for ax in range(3): hit &= (v[:, :, ax].min(1) <= h[ax]) & (v[:, :, ax].max(1) >= -h[ax])
    n = np.cross(e[0], e[1]); hit &= np.abs(np.einsum("ij,ij->i", n, v[:, 0])) <= np.abs(n) @ h
    for ei in e:
        for ax in range(3):
            a = np.zeros(3); a[ax] = 1.0; L = np.cross(ei, a); p = np.einsum("ijk,ik->ij", v, L); r = np.abs(L) @ h
            hit &= (p.min(1) <= r) & (p.max(1) >= -r)
    return hit


def read_path(path, tag, scale):
    pts = []
    for ln in open(path, errors="ignore"):
        if tag:
            if tag not in ln: continue
            m = re.search(r"t=(-?[\d.]+).*?p=(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)", ln)
            if m: pts.append([float(x) for x in m.groups()])
        else:
            v = ln.replace(",", " ").split()
            if len(v) >= 4:
                try: pts.append([float(x) for x in v[:4]])
                except ValueError: pass
    P = np.array(pts, float)
    if len(P) == 0: raise SystemExit(f"no path samples in {path}")
    P[:, 1:] *= scale
    return P


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path"); ap.add_argument("glbs", nargs="+"); ap.add_argument("--sphere", type=float); ap.add_argument("--box")
    ap.add_argument("--lift", type=float, default=0.0); ap.add_argument("--tol", type=float, default=0.015); ap.add_argument("--tag")
    ap.add_argument("--scale", type=float, default=1.0); ap.add_argument("--frame", default="zup"); ap.add_argument("--prefix", default="")
    a = ap.parse_args()
    if (a.sphere is None) == (a.box is None): raise SystemExit("give exactly one of --sphere R or --box HX,HY,HZ")
    files = []
    for g in a.glbs:
        files += [os.path.join(g, f) for f in sorted(os.listdir(g)) if f.endswith(".glb") and f.startswith(a.prefix)] if os.path.isdir(g) else [g]
    parts = [gltf_tris.triangles(f, a.frame) for f in files]
    T = np.concatenate([p[0] for p in parts]); N = np.concatenate([np.char.add(os.path.basename(f)[:-4] + ":", p[1]) for f, p in zip(files, parts)])
    lo, hi = T.min(1), T.max(1)
    P = read_path(a.path, a.tag, a.scale)
    h = np.array([float(x) for x in a.box.split(",")]) if a.box else None
    reach = (h if h is not None else np.full(3, a.sphere))
    hits = []
    for t, x, y, z in P:
        c = np.array([x, y, z + a.lift])
        near = np.all(lo <= c + reach, 1) & np.all(hi >= c - reach, 1)
        if not near.any(): continue
        idx = np.nonzero(near)[0]
        if h is not None:
            k = tri_box(T[idx], c, h)
            if k.any(): hits.append((t, c, 0.0, N[idx[k][0]]))
        else:
            q = closest_on_tris(c, T[idx, 0], T[idx, 1], T[idx, 2]); d = np.linalg.norm(q - c, axis=1); j = int(np.argmin(d))
            if d[j] < a.sphere - a.tol: hits.append((t, c, a.sphere - d[j], N[idx[j]]))
    ev = []
    for hh in hits:
        if ev and hh[0] - ev[-1][-1][0] < 0.2: ev[-1].append(hh)
        else: ev.append([hh])
    for e in sorted(ev, key=lambda e: -max(x[2] for x in e)):
        w = max(e, key=lambda x: x[2])
        depth = f" depth {w[2] * 100:.1f} cm" if a.sphere else ""
        print(f"PATH_HIT t {e[0][0]:.2f}-{e[-1][0]:.2f} frames {len(e)}{depth} at ({w[1][0]:.2f}, {w[1][1]:.2f}, {w[1][2]:.2f}) {w[3]}")
    print(f"PATH_{'HITS' if hits else 'CLEAR'} samples={len(P)} hits={len(hits)} events={len(ev)} meshes={len(files)} triangles={len(T)}")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()

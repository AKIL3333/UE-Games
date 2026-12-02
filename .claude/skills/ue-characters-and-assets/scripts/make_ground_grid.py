#!/usr/bin/env python3
"""A height grid of the ground the camera sees, made from the ground GLBs, for the game to stand things on.

    python3 make_ground_grid.py <glb file | dir> ... --out Content/Data/Ground.bin [--prefix SM_Ground] [--step 0.1]
                                [--tag GRND] [--frame zup] [--allow-down]
    python3 make_ground_grid.py <same sources> --out <same .bin> --check       exit 1 when the grid is older than its GLBs

Why: placing set dressing and feet by physics traces fails silently (an imported terrain without cooked collision is never hit,
and every placement falls back to a guess: bushes floating 0.35-0.86 m over a headland, trees sunk into banks, a whole world of
props missing); the rules' own floor differs from the decimated mesh by centimetres. Read this grid instead: the highest surface
of the drawn ground at every sample, interpolated bilinearly. Use a step fine enough for kerbs and steps (0.25 m or less near
streets; 2 cm under small characters' feet).

It refuses (exit 1) ground triangles facing down (normal z < -0.5): a face-down ground strip is culled from every lens above
it, but the grid would still stand things on it (a lane built face down stood pots, a trike and pups 15 cm in the air over the
meadow under it). --allow-down skips that test for sources that really have undersides. After writing, it checks itself
against the exact triangles at random points and prints the error (p50, p99).

File (little-endian): 4-byte tag, int32 version 1, int32 nx, ny, float x0, y0 (the first sample, metres), float step (m),
float base (m), then ny rows of nx int16 heights in mm above base (-32768 = no ground under that sample). Beside it, a .json
with the sources' sha256 (for --check), the step and the size. Coordinates are the GLBs' after --frame (zup: Blender's frame,
x right, y forward, z up). Stage the .bin in Content (Content/Data, staged as UFS) so a packaged game has it, and keep a byte
copy in RawAssets written by the same script. Needs numpy; gltf_tris.py beside this file.
"""
import argparse, hashlib, json, os, struct, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gltf_tris  # noqa: E402

NONE = -32768


def sources(paths, prefix):
    out = []
    for p in paths:
        if os.path.isdir(p): out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.endswith(".glb") and f.startswith(prefix)]
        else: out.append(p)
    return sorted(out)


def digest(files): return {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in files}


def raster(T, x0, y0, nx, ny, step):
    """the highest surface over every sample (a z-buffer over the triangles)"""
    H = np.full((ny, nx), -1e9)
    A, B, C = T[:, 0], T[:, 1], T[:, 2]
    lo = np.floor((np.minimum(np.minimum(A[:, :2], B[:, :2]), C[:, :2]) - (x0, y0)) / step).astype(int)
    hi = np.ceil((np.maximum(np.maximum(A[:, :2], B[:, :2]), C[:, :2]) - (x0, y0)) / step).astype(int)
    span = np.maximum(hi - lo + 1, 1)
    for sx in np.unique(span[:, 0]):                         # triangles grouped by the size of their sample box
        for sy in np.unique(span[span[:, 0] == sx, 1]):
            m = np.nonzero((span[:, 0] == sx) & (span[:, 1] == sy))[0]
            ch = max(1, 1500000 // int(sx * sy))
            for c0 in range(0, len(m), ch):
                k = m[c0:c0 + ch]
                ii = lo[k, 0][:, None, None] + np.arange(sx)[None, None, :]; jj = lo[k, 1][:, None, None] + np.arange(sy)[None, :, None]
                ii, jj = np.broadcast_arrays(ii, jj)
                px = x0 + ii * step; py = y0 + jj * step
                a = A[k][:, None, None, :]; b = B[k][:, None, None, :]; c = C[k][:, None, None, :]
                v0x, v0y = c[..., 0] - a[..., 0], c[..., 1] - a[..., 1]; v1x, v1y = b[..., 0] - a[..., 0], b[..., 1] - a[..., 1]
                v2x, v2y = px - a[..., 0], py - a[..., 1]
                d00 = v0x * v0x + v0y * v0y; d01 = v0x * v1x + v0y * v1y; d11 = v1x * v1x + v1y * v1y
                d20 = v2x * v0x + v2y * v0y; d21 = v2x * v1x + v2y * v1y; den = d00 * d11 - d01 * d01
                ok = np.abs(den) > 1e-14; den = np.where(ok, den, 1.0)
                u = (d11 * d20 - d01 * d21) / den; v = (d00 * d21 - d01 * d20) / den
                inside = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (ii >= 0) & (jj >= 0) & (ii < nx) & (jj < ny)
                z = a[..., 2] + u * (c[..., 2] - a[..., 2]) + v * (b[..., 2] - a[..., 2])
                np.maximum.at(H, (jj[inside], ii[inside]), z[inside])
    return H


def exact_top(T, x, y):
    """highest triangle surface at one point, or None"""
    A, B, C = T[:, 0], T[:, 1], T[:, 2]
    near = (np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]) <= x) & (np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0]) >= x) & \
           (np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1]) <= y) & (np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1]) >= y)
    if not near.any(): return None
    a, b, c = A[near], B[near], C[near]
    v0 = c[:, :2] - a[:, :2]; v1 = b[:, :2] - a[:, :2]; v2 = np.array([x, y]) - a[:, :2]
    d00 = (v0 * v0).sum(1); d01 = (v0 * v1).sum(1); d11 = (v1 * v1).sum(1); d20 = (v2 * v0).sum(1); d21 = (v2 * v1).sum(1)
    den = d00 * d11 - d01 * d01; ok = np.abs(den) > 1e-14; den = np.where(ok, den, 1)
    u = (d11 * d20 - d01 * d21) / den; v = (d00 * d21 - d01 * d20) / den
    ins = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    if not ins.any(): return None
    return float((a[:, 2] + u * (c[:, 2] - a[:, 2]) + v * (b[:, 2] - a[:, 2]))[ins].max())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sources", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--prefix", default="")
    ap.add_argument("--step", type=float, default=0.1); ap.add_argument("--tag", default="GRND"); ap.add_argument("--frame", default="zup")
    ap.add_argument("--allow-down", action="store_true"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files = sources(a.sources, a.prefix)
    if not files: raise SystemExit("no ground GLBs found")
    jpath = os.path.splitext(a.out)[0] + ".json"
    if a.check:
        old = json.load(open(jpath))["sources"] if os.path.exists(jpath) else {}
        if old != digest(files): print(f"GROUND_STALE: the ground GLBs changed since {a.out} was made; rerun make_ground_grid.py"); sys.exit(1)
        print("GROUND_OK", len(files), "ground meshes"); return
    T = np.concatenate([gltf_tris.triangles(f, a.frame)[0] for f in files])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ln = np.linalg.norm(n, axis=1); keep = ln > 1e-12
    T, n = T[keep], n[keep] / ln[keep][:, None]
    down = int((n[:, 2] < -0.5).sum())
    if down and not a.allow_down:
        c = T[n[:, 2] < -0.5].mean(1)
        print(f"GROUND_FACE_DOWN {down} triangles face down (e.g. at {c[0].round(2).tolist()}): a face-down ground is culled from above "
              f"but the grid would stand things on it. Fix the facing in the builder, or pass --allow-down."); sys.exit(1)
    st = a.step; lo = T[..., :2].reshape(-1, 2).min(0); hi = T[..., :2].reshape(-1, 2).max(0)
    x0, y0 = float(np.floor(lo[0] / st) * st), float(np.floor(lo[1] / st) * st)
    nx = int(np.ceil((hi[0] - x0) / st)) + 1; ny = int(np.ceil((hi[1] - y0) / st)) + 1
    H = raster(T, x0, y0, nx, ny, st)
    have = H > -1e8; base = float(np.floor(H[have].min() * 10) / 10)
    Q = np.full(H.shape, NONE, np.int16); Q[have] = np.clip(np.round((H[have] - base) * 1000), -32767, 32767).astype(np.int16)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(struct.pack("<4siiiffff", a.tag.encode()[:4].ljust(4, b"_"), 1, nx, ny, x0, y0, st, base)); f.write(Q.tobytes())
    json.dump({"sources": digest(files), "step": st, "nx": nx, "ny": ny, "frame": a.frame}, open(jpath, "w"), indent=1, sort_keys=True)
    # self-check: the bilinear grid against the exact highest triangle at random points inside covered cells
    G = np.where(Q == NONE, np.nan, Q / 1000.0 + base); rng = np.random.default_rng(1); err = []
    for _ in range(4000):
        x = rng.uniform(lo[0], hi[0]); y = rng.uniform(lo[1], hi[1]); fx = (x - x0) / st; fy = (y - y0) / st
        i, j = int(fx), int(fy)
        if i >= nx - 1 or j >= ny - 1: continue
        cell = G[j:j + 2, i:i + 2]
        if np.isnan(cell).any(): continue
        u, v = fx - i, fy - j; g = (cell[0, 0] * (1 - u) + cell[0, 1] * u) * (1 - v) + (cell[1, 0] * (1 - u) + cell[1, 1] * u) * v
        e = exact_top(T, x, y)
        if e is not None: err.append(abs(g - e))
    p = np.percentile(err, [50, 99]) if err else [float("nan")] * 2
    print(f"GROUND {len(T)} triangles from {len(files)} meshes -> {a.out} ({nx}x{ny} at {st} m, {have.mean() * 100:.1f}% covered, "
          f"base {base} m); grid vs exact: p50 {p[0] * 100:.1f} cm, p99 {p[1] * 100:.1f} cm over {len(err)} points")


if __name__ == "__main__":
    main()

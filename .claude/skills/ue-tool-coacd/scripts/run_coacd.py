#!/usr/bin/env python3
"""run_coacd.py <in.obj> <out_hulls.obj> [threshold] [--seed N] [--no-preprocess] [--max-verts N]

CoACD (MIT) convex decomposition of one prop. Writes each hull as its own object and prints hull count, seconds, the hulls'
total volume against the mesh's convex hull, and the most vertices in any hull.

  --seed N          fixed seed (default 0): the same mesh gives the same hulls on every run; cache them by the mesh's sha256
  --no-preprocess   skip CoACD's voxel (manifold) pass. Use it for open nets and thin sheets given a skin in prep_props.py
                    (skin=0.02): with the pass on, a net becomes a ~15 cm shell
  --max-verts N     the most vertices per hull (default 256, Unreal's limit for a convex element)

Weld UV-seam splits before this (prep_props.py welds at 1 mm by default): an unwelded tyre made 144 hulls, welded 39.
Then check the hulls with check_hulls.py.
"""
import argparse, time
import coacd, trimesh, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("threshold", nargs="?", type=float, default=0.05)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--no-preprocess", action="store_true")
ap.add_argument("--max-verts", type=int, default=256)
a = ap.parse_args()

m = trimesh.load(a.src, force="mesh")
coacd.set_log_level("error")
t0 = time.time()
parts = coacd.run_coacd(coacd.Mesh(np.asarray(m.vertices), np.asarray(m.faces)), threshold=a.threshold, seed=a.seed,
                        preprocess_mode="off" if a.no_preprocess else "auto", max_ch_vertex=a.max_verts)
dt = time.time() - t0
with open(a.dst, "w") as f:
    base = 1
    for i, (v, fc) in enumerate(parts):
        f.write("o hull_%02d\n" % i)
        for p in v:
            f.write("v %.6f %.6f %.6f\n" % tuple(p))
        for t in fc:
            f.write("f %d %d %d\n" % (t[0] + base, t[1] + base, t[2] + base))
        base += len(v)
vol = sum(trimesh.Trimesh(v, fc).volume for v, fc in parts)
print("COACD %s threshold=%.3f seed=%d preprocess=%s hulls=%d seconds=%.1f hull_volume=%.4f convex_hull_volume=%.4f verts_per_hull_max=%d"
      % (a.src.rsplit("/", 1)[-1], a.threshold, a.seed, "off" if a.no_preprocess else "auto", len(parts), dt, vol, m.convex_hull.volume,
         max(len(v) for v, _ in parts)))

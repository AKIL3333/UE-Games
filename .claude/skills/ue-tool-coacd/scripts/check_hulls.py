#!/usr/bin/env python3
"""check_hulls.py <render.obj> <hulls.obj> [--cover 0.03] [--ball R --box x0,y0,z0,x1,y1,z1 [--step S]] [--max-verts 256]

Checks CoACD hulls against the prop they stand for, in the OBJ's units (metres from prep_props.py):
  cover:     every drawn vertex lies inside a hull or within --cover of one (default 3 cm). An uncovered vertex is a part
             of the prop that things pass through.
  clearance: ball centres on a grid filling --box (an opening: a goal mouth, a pail's inside, a hoop, a hole) must each sit at
             least the ball's radius from every hull. A blocked centre means the opening is closed to that ball: the
             importer's single hull fails this, and so do hulls that bridge a gap.
  budget:    every hull at most --max-verts vertices (Unreal's convex limit is 256).
Prints HULLS and CLEAR lines; exit 1 on any uncovered vertex, blocked centre or oversized hull.
Needs trimesh, scipy and rtree (rtree for the nearest-point queries; ue-game-tools install_tools.sh installs it).
"""
import argparse, sys
import numpy as np, trimesh
from scipy.spatial import ConvexHull


def read_hulls(path):
    hulls, cur, verts = [], [], []
    for line in open(path):
        if line.startswith("o ") or line.startswith("g "):
            if cur:
                hulls.append(cur)
            cur = []
        elif line.startswith("v "):
            p = [float(x) for x in line.split()[1:4]]
            verts.append(p)
            cur.append(len(verts) - 1)
    if cur:
        hulls.append(cur)
    V = np.array(verts)
    return [V[sorted(set(h))] for h in hulls if len(h) >= 4]


def build(hull_pts):
    out = []
    for P in hull_pts:
        ch = ConvexHull(P)
        mesh = trimesh.Trimesh(P, ch.simplices, process=False)   # surface distance only: winding does not matter
        out.append((ch.equations, mesh, len(P)))
    return out


def plane_dist(H, X):
    """Largest signed plane distance per point, per hull: <= 0 inside; > 0 is a lower bound of the true distance outside."""
    return np.stack([(X @ eq[:, :3].T + eq[:, 3]).max(axis=1) for eq, _, _ in H], axis=1)


def distances(H, X):
    """Distance from each point to the nearest hull (0 inside)."""
    pd = plane_dist(H, X)
    best = np.where(pd.min(axis=1) <= 0, 0.0, np.inf)
    for j, (_, mesh, _) in enumerate(H):
        out = (pd[:, j] > 0) & (pd[:, j] < best)
        if out.any():
            _, d, _ = mesh.nearest.on_surface(X[out])
            best[out] = np.minimum(best[out], d)
    return best, pd.min(axis=1) <= 0


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("render"); ap.add_argument("hulls")
ap.add_argument("--cover", type=float, default=0.03)
ap.add_argument("--ball", type=float, default=0.0)
ap.add_argument("--box", default="")
ap.add_argument("--step", type=float, default=0.0, help="grid step for ball centres (default: the ball's radius)")
ap.add_argument("--max-verts", type=int, default=256)
a = ap.parse_args()

H = build(read_hulls(a.hulls))
m = trimesh.load(a.render, force="mesh")
X = np.asarray(m.vertices)
d, _ = distances(H, X)
unc = int((d > a.cover).sum())
mv = max(n for _, _, n in H)
over = sum(1 for _, _, n in H if n > a.max_verts)
print("HULLS %s hulls=%d verts_per_hull_max=%d over_limit=%d cover_worst=%.4f uncovered=%d/%d (cover %.3f)"
      % (a.hulls.rsplit("/", 1)[-1], len(H), mv, over, float(d.max()), unc, len(X), a.cover))
bad = unc > 0 or over > 0
if a.ball > 0 and a.box:
    b = [float(v) for v in a.box.split(",")]
    s = a.step or a.ball
    ax = [np.arange(b[k] + s / 2, b[k + 3], s) for k in range(3)]
    C = np.stack(np.meshgrid(*ax, indexing="ij"), axis=-1).reshape(-1, 3)
    dc, inside = distances(H, C)
    blocked = int((dc < a.ball).sum())
    print("CLEAR centres=%d ball=%.3f blocked=%d inside_a_hull=%d worst_clearance=%.4f"
          % (len(C), a.ball, blocked, int(inside.sum()), float(dc.min())))
    bad = bad or blocked > 0
print("HULLS_%s" % ("FAIL" if bad else "OK"))
sys.exit(1 if bad else 0)

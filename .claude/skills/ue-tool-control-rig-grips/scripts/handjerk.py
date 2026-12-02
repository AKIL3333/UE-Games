#!/usr/bin/env python3
"""(Reads per-frame hand log lines (GRIPF, HANDF, POVF, CAMF): log the same fields from your game; the field layout is in the parser below.)
handjerk.py <game log from a -handlog run> [thresh_cm]
What the viewer sees of the first-person hand and what it holds, frame by frame: the wrist, the thumb and forefinger tips and
the held piece are put in the drawn camera's frame (POVF: the camera manager's view), then each one's per-frame step and
the change in that step (a jolt) are measured. Prints the frames whose jolt is far above the motion around them, the frames
where the drawn view differs from the one the game set (a stale camera), and where a held piece pops (appears away from the
hand, or changes in one frame)."""
import re, sys, math
import numpy as np

log = sys.argv[1]; TH = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
H, P = {}, {}
for ln in open(log, errors="ignore"):
    if "HANDF" in ln:
        a = ln.split("HANDF ")[1].split()
        n = int(a[0]); t = float(a[1])
        f = lambda i, k=3: [float(x) for x in a[i:i + k]]
        H[n] = dict(t=t, cam=f(3, 6), wr=f(10), th=f(14), ix=f(18), held=int(a[22]), hp=f(23), hr=f(26), reach=float(a[30]), grip=int(a[32]))
    elif "POVF" in ln:
        a = ln.split("POVF ")[1].split()
        P[int(a[0])] = [float(x) for x in a[1:7]]


def basis(p, y, r):
    p, y, r = map(math.radians, (p, y, r))
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    X = np.array([cp * cy, cp * sy, sp])
    Y = np.array([sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp])
    Z = np.array([-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp])
    return X, Y, Z


def tocam(pov, w):
    X, Y, Z = basis(*pov[3:6]); d = np.array(w) - np.array(pov[:3])
    return np.array([d @ X, d @ Y, d @ Z])


fr = sorted(n for n in H if n in P)
stale = [n for n in fr if np.linalg.norm(np.array(P[n][:3]) - np.array(H[n]["cam"][:3])) > 0.05 or abs(((P[n][4] - H[n]["cam"][4]) + 180) % 360 - 180) > 0.01]
print(f"frames {len(fr)}  drawn view != set view: {len(stale)}", stale[:20])
# screen-plane positions (cm at the object's depth -> degrees of view): the sideways and up angles
def ang(c): return np.degrees(np.arctan2(c[1], c[0])), np.degrees(np.arctan2(c[2], c[0]))
for key in ("wr", "ix", "hp"):
    seq = []
    for n in fr:
        h = H[n]
        if key == "hp" and h["held"] < 0: seq.append(None); continue
        c = tocam(P[n], h[key])
        # only what is on screen (78 deg across at 16:9: 39 deg each side, 24 up and down, with a margin): off screen a point near the
        # camera's plane turns its angle by hundreds of degrees in a frame and means nothing
        if c[0] < 3.0 or abs(c[1]) > c[0] * math.tan(math.radians(42)) or abs(c[2]) > c[0] * math.tan(math.radians(27)): seq.append(None); continue
        seq.append(np.array(ang(c)))
    out = []
    for i in range(2, len(fr)):
        a, b, c = seq[i - 2], seq[i - 1], seq[i]
        if a is None or b is None or c is None or fr[i] - fr[i - 2] != 2: continue
        v1, v2 = b - a, c - b; jolt = np.linalg.norm(v2 - v1)
        out.append((fr[i], H[fr[i]]["t"], jolt, np.linalg.norm(v2), np.linalg.norm(v1)))
    if not out: continue
    j = np.array([o[2] for o in out])
    print(f"--- {key}: frames {len(out)}  jolt deg/frame^2 median {np.median(j):.3f} p99 {np.percentile(j, 99):.3f} max {j.max():.3f}")
    for k, o in enumerate(out):
        loc = np.median(j[max(0, k - 15):k + 15])
        if o[2] > max(TH, 6 * loc):
            h = H[o[0]]
            print(f"  f{o[0]} t={o[1]:.3f} jolt={o[2]:.2f} step={o[3]:.2f} prev={o[4]:.2f} reach={h['reach']:.2f} grip={h['grip']} held={h['held']}")
# the view itself in play (CAMF, every frame): its turn and its travel, jolts against the motion around them
cam = []
for ln in open(log, errors="ignore"):
    if "CAMF" in ln:
        a = ln.split("CAMF ")[1].split()
        cam.append((float(a[0]), np.array([float(a[1]), float(a[2]), float(a[3])]), float(a[4]), float(a[5]), int(a[16])))
if len(cam) > 3:
    def wrap(d): return (d + 180.0) % 360.0 - 180.0
    rows = []
    for i in range(2, len(cam)):
        (t0, p0, pi0, y0, _), (t1, p1, pi1, y1, _), (t2, p2, pi2, y2, s2) = cam[i - 2], cam[i - 1], cam[i]
        r1 = np.array([wrap(y1 - y0), pi1 - pi0]); r2 = np.array([wrap(y2 - y1), pi2 - pi1])
        rows.append((t2, np.linalg.norm(r2 - r1), np.linalg.norm((p2 - p1) - (p1 - p0)), s2))
    rj = np.array([r[1] for r in rows]); tj = np.array([r[2] for r in rows])
    print(f"--- view: frames {len(rows)}  turn jolt deg/frame^2 p99 {np.percentile(rj, 99):.3f} max {rj.max():.3f}; travel jolt cm/frame^2 p99 {np.percentile(tj, 99):.3f} max {tj.max():.3f}")
    for k, (t, a_, b_, s_) in enumerate(rows):
        la, lb = np.median(rj[max(0, k - 15):k + 15]), np.median(tj[max(0, k - 15):k + 15])
        if a_ > max(0.35, 6 * la) or b_ > max(0.5, 6 * lb):
            print(f"  view t={t:.3f} turn_jolt={a_:.2f} travel_jolt={b_:.2f} search={s_}")
# held piece: appears / changes, and its distance to the pinch (thumb-forefinger midpoint)
prev = None
for n in fr:
    h = H[n]; cur = h["held"]
    if cur != prev:
        d = np.linalg.norm(np.array(h["hp"]) - (np.array(h["th"]) + np.array(h["ix"])) / 2) if cur >= 0 else -1
        print(f"held {prev} -> {cur} at f{n} t={h['t']:.3f} pinch-dist={d:.1f} cm")
    prev = cur

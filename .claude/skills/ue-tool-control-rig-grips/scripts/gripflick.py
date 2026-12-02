#!/usr/bin/env python3
"""(Reads per-frame hand log lines (GRIPF, HANDF, POVF, CAMF): log the same fields from your game; the field layout is in the parser below.)
gripflick.py <game log from a -handlog run>
The held piece in the hand, frame by frame (GRIPF): its hold relative to the hand bone (the socket) and its turn as the
camera draws it (POVF). Reports per frame the socket's turn and slide, and flags back-and-forth: a turn that reverses the
previous frame's turn (the piece swinging one way then the other, frame on frame, reads as a flicker)."""
import sys, math
import numpy as np

log = sys.argv[1]
G, P = {}, {}
for ln in open(log, errors="ignore"):
    if "GRIPF" in ln:
        a = ln.split("GRIPF ")[1].split()
        n = int(a[0]); f = lambda i, k: np.array([float(x) for x in a[i:i + k]])
        G[n] = dict(who=int(a[1]), st=f(3, 3), sq=f(6, 4), pq=f(11, 4), pc=f(16, 3), th=f(20, 3), ix=f(24, 3), gm=float(a[28]))
    elif "POVF" in ln:
        a = ln.split("POVF ")[1].split()
        P[int(a[0])] = [float(x) for x in a[1:7]]


def qmul(a, b):
    x1, y1, z1, w1 = a; x2, y2, z2, w2 = b
    return np.array([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2])


def qinv(q): return np.array([-q[0], -q[1], -q[2], q[3]])


def rotvec(q):
    if q[3] < 0: q = -q
    s = np.linalg.norm(q[:3]); ang = 2 * math.atan2(s, q[3])
    return np.zeros(3) if s < 1e-9 else q[:3] / s * math.degrees(ang)


def rq(p, y, r):      # UE FRotator -> quat
    p, y, r = map(math.radians, (p, y, r))
    sp, cp, sy, cy, sr, cr = math.sin(p / 2), math.cos(p / 2), math.sin(y / 2), math.cos(y / 2), math.sin(r / 2), math.cos(r / 2)
    return np.array([cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy])


fr = sorted(G)
rows = []
for i in range(2, len(fr)):
    n0, n1, n2 = fr[i - 2], fr[i - 1], fr[i]
    if n2 - n0 != 2 or not (G[n0]["who"] == G[n1]["who"] == G[n2]["who"]): continue
    a, b, c = G[n0], G[n1], G[n2]
    # the socket (hand-relative): its turn this frame and last
    s1, s2 = rotvec(qmul(b["sq"], qinv(a["sq"]))), rotvec(qmul(c["sq"], qinv(b["sq"])))
    t1, t2 = b["st"] - a["st"], c["st"] - b["st"]
    # as drawn: the piece's turn relative to the camera
    cam = lambda n, g: qmul(qinv(rq(*P[n][3:6])), g["pq"]) if n in P else None
    ca, cb, cc = cam(n0, a), cam(n1, b), cam(n2, c)
    v1 = rotvec(qmul(cb, qinv(ca))) if ca is not None and cb is not None else np.zeros(3)
    v2 = rotvec(qmul(cc, qinv(cb))) if cb is not None and cc is not None else np.zeros(3)
    rev = lambda x, y: float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
    rows.append((n2, c["who"], np.linalg.norm(s2), rev(s1, s2), np.linalg.norm(t2), rev(t1, t2), np.linalg.norm(v2), np.linalg.norm(v2 - v1)))
if not rows: print("no GRIPF"); sys.exit()
R = np.array([r[2:] for r in rows])
for who in sorted(set(r[1] for r in rows)):
    m = np.array([r[1] == who for r in rows]); X = R[m]
    flips = ((X[:, 0] > 0.5) & (X[:, 1] < -0.5)).sum()
    tflips = ((X[:, 2] > 0.15) & (X[:, 3] < -0.5)).sum()
    print(f"piece {who}: frames {m.sum()}  socket turn deg/frame median {np.median(X[:,0]):.2f} p99 {np.percentile(X[:,0],99):.2f} max {X[:,0].max():.2f}  "
          f"back-and-forth turns(>0.5deg) {flips}  slide cm/frame p99 {np.percentile(X[:,2],99):.3f} back-and-forth slides(>1.5mm) {tflips}  "
          f"drawn turn jolt deg/frame^2 p99 {np.percentile(X[:,5],99):.2f} max {X[:,5].max():.2f}")
bad = [r for r in rows if (r[2] > 0.5 and r[3] < -0.5) or (r[4] > 0.15 and r[5] < -0.5) or r[7] > 3.0]
print("worst frames (frame piece sockturn rev slide rev drawnturn drawnjolt):")
for r in sorted(bad, key=lambda r: -max(r[2], r[7]))[:25]: print("  ", r[0], r[1], " ".join(f"{x:.2f}" for x in r[2:]))

# the thumb and forefinger tips against the wrist (HANDF), while a piece is held: a step that reverses the last one (back and
# forth, frame on frame) of over 1 mm is a finger flicker
H = {}
for ln in open(log, errors="ignore"):
    if "HANDF" in ln:
        a = ln.split("HANDF ")[1].split()
        f = lambda i: np.array([float(x) for x in a[i:i + 3]])
        H[int(a[0])] = dict(wr=f(10), th=f(14), ix=f(18), grip=int(a[32]))
hf = sorted(n for n in H if H[n]["grip"] >= 0)
for key in ("th", "ix"):
    flick, steps = [], []
    for i in range(2, len(hf)):
        n0, n1, n2 = hf[i - 2], hf[i - 1], hf[i]
        if n2 - n0 != 2: continue
        r = [H[n][key] - H[n]["wr"] for n in (n0, n1, n2)]
        v1, v2 = r[1] - r[0], r[2] - r[1]; steps.append(np.linalg.norm(v2))
        if np.linalg.norm(v1) > 0.1 and np.linalg.norm(v2) > 0.1 and np.dot(v1, v2) < -0.5 * np.linalg.norm(v1) * np.linalg.norm(v2): flick.append((n2, round(float(np.linalg.norm(v2)), 2)))
    print(f"{key} tip vs wrist while held: frames {len(steps)} step cm/frame p99 {np.percentile(steps, 99):.3f}  back-and-forth (>1mm) {len(flick)}", flick[:12])

# the pinch: how far apart the thumb and forefinger tips are while each piece is held (the pads meet on it: about the piece's
# thickness plus the two pads, 2-4 cm), and how much that changes frame to frame
for who in sorted(set(g["who"] for g in G.values())):
    d = np.array([np.linalg.norm(G[n]["th"] - G[n]["ix"]) for n in fr if G[n]["who"] == who])
    if len(d): print(f"piece {who}: thumb-forefinger tip gap cm median {np.median(d):.2f} min {d.min():.2f} max {d.max():.2f}  step p99 {np.percentile(np.abs(np.diff(d)), 99) if len(d) > 1 else 0:.3f}")

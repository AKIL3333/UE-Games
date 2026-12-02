"""Clearance of the middle, ring and little fingers from a ring (a hole with a band) held in the key pinch, for several finger
curls and ring tilts about the pinch line; and of all fingers from a flat card for several gaps. Edit the shapes for your object."""
import sys, math, numpy as np
import os
GAP_ARG = sys.argv[1] if len(sys.argv) > 1 else '1.2'      # the pinch gap (cm); run `python keypinch.py GAP` first
sys.argv = ['x', GAP_ARG]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'keypinch.py')).read().split('best = None')[0]
exec(src)


def basis(X, Z):
    X = X / np.linalg.norm(X); Z = Z - X * np.dot(Z, X); Z /= np.linalg.norm(Z)
    return np.column_stack([X, np.cross(Z, X), Z])


def rot(axis, deg, v):
    axis = axis / np.linalg.norm(axis); a = math.radians(deg)
    return v * math.cos(a) + np.cross(axis, v) * math.sin(a) + axis * np.dot(axis, v) * (1 - math.cos(a))


KEY = 'key_%s.npy' % float(GAP_ARG)
if not os.path.exists(KEY):
    sys.exit('%s not found: run "python keypinch.py %s" in this folder first' % (KEY, GAP_ARG))
x = np.load(KEY)


def finger_samples(c, ds):
    out = []
    for d in ds:
        pts = [c[(d, 0)][0], c[(d, 1)][0], c[(d, 2)][0], tip(c, d)]
        for k in range(3):
            for u in np.linspace(0, 1, 9): out.append((d, k, pts[k] + (pts[k + 1] - pts[k]) * u))
    return out


Dl = np.array([0.7071, 0.7071, 0.])
a_, b_ = 2.78, 2.29
r_mid = 1 / math.sqrt((Dl[0] / a_) ** 2 + (Dl[1] / b_) ** 2)
RimL = np.array([Dl[0] * r_mid, Dl[1] * r_mid, 0.45])
band = [np.array([a_ * math.cos(t), b_ * math.sin(t), 0.4]) for t in np.linspace(0, 2 * math.pi, 120, endpoint=False)]
for tuck in ([15, 20, 12], [8, 12, 8], [0, 4, 4], [-8, 0, 0]):
    for k in (2, 3, 4): TUCK[k] = [tuck[0] + 8 * (k - 2), tuck[1] + 6 * (k - 2), tuck[2] + 4 * (k - 2)]
    c = fk(x); Q, side, pad, padn, it = parts(c)
    A = -side; P = (pad - side * RT + Q + side * RI) / 2
    rn0 = it - c[(1, 2)][0]; rn0 = rn0 - A * np.dot(rn0, A)
    for beta in (-60, -40, -20, 0, 20):
        for sg in (1, -1):
            rn = rot(A, beta, rn0) * sg
            Ql = basis(Dl, np.array([0, 0, 1.]))
            R = basis(-A, rn) @ Ql.T
            org = P - R @ RimL
            bw = [org + R @ b for b in band]
            worst = 9; wd = None
            for (d, kk, p) in finger_samples(c, (1, 2, 3, 4)):
                if d == 1 and kk == 2: continue
                m = min(np.linalg.norm(p - q) for q in bw) - 0.6 - (0.85 if kk < 2 else 0.75)
                if m < worst: worst, wd = m, (d, kk)
            print('tuck', TUCK[2], 'beta', beta, 'sign', sg, 'worst clearance %.2f' % worst, wd)

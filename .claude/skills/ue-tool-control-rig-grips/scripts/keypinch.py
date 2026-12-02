"""Key (lateral) pinch on the dumped hand: the thumb's pad presses on the side (thumb side) of the curled forefinger's last two
segments, the held piece between. Prints Pinch() constants: thumb base delta quat, thumb hinges, forefinger bends (deg about -Z).
Usage: python keypinch.py GAP      (GAP = the held piece's thickness at the pinch, cm).
TUCK = the other fingers' fixed curl; RT/RI = thumb / forefinger half thickness. Writes key_<GAP>.npy."""
import sys, math, numpy as np
from scipy.optimize import minimize
from hand_fk import B, qmul, qrot, qaxis, qinv, BEND, THUMB      # (same folder; BEND_AXIS / THUMB_AXIS env, see hand_fk.py)

GAP = float(sys.argv[1]) if len(sys.argv) > 1 else 1.2
TUCK = {2: [30, 40, 24], 3: [38, 46, 26], 4: [46, 50, 28]}
RT, RI = 0.8, 0.75      # thumb / forefinger half thickness at the contact


def qrv(rv):
    a = np.linalg.norm(rv)
    return np.array([0, 0, 0, 1.]) if a < 1e-9 else qaxis(rv / a, math.degrees(a))


def fk(x):
    out = {}
    for d in range(5):
        pos = np.zeros(3); q = np.array([0, 0, 0, 1.])
        for j in range(3):
            b = B['f%d%d' % (d, j)]; lq = b['lq']
            if d == 0: lq = qmul(lq, qrv(np.radians(x[0:3]))) if j == 0 else qmul(lq, qaxis(THUMB, x[2 + j]))
            elif d == 1: lq = qmul(lq, qaxis(BEND, x[5 + j]))
            else: lq = qmul(lq, qaxis(BEND, TUCK[d][j]))
            pos = pos + qrot(q, b['lt']); q = qmul(q, lq)
            out[(d, j)] = (pos.copy(), q.copy())
    return out


def tip(c, d): a, b = c[(d, 1)][0], c[(d, 2)][0]; return b + (b - a) * 0.85


def parts(c):
    it = tip(c, 1); j2 = c[(1, 2)][0]; j1 = c[(1, 1)][0]
    # the forefinger's side toward the thumb, measured (not a bone axis, which differs by rig): from the little finger's knuckle to
    # the index knuckle, square to the forefinger's last segment
    seg = it - j2; seg = seg / np.linalg.norm(seg)
    side = c[(1, 0)][0] - c[(4, 0)][0]; side = side - seg * (side @ seg); side = side / np.linalg.norm(side)
    Q = j2 + (it - j2) * 0.45                              # on the side of the last segment, a little short of its middle
    tt = tip(c, 0); t2 = c[(0, 2)][0]
    pad = tt + (t2 - tt) * 0.3
    padn = qrot(c[(0, 2)][1], np.array([0, -1., 0]))      # the thumb pad's facing (bone -Y, as the fingers)
    return Q, side, pad, padn, it


def cost(x):
    c = fk(x); Q, side, pad, padn, it = parts(c)
    want = Q + side * (RI + GAP + RT)
    e = 30 * np.sum((pad - want) ** 2)
    e += 6 * (1 - np.dot(padn, -side))                    # the thumb's pad on the forefinger's side, facing it
    e += 0.003 * sum((x[5 + j] - [40, 50, 30][j]) ** 2 for j in range(3))
    for v in x[5:8]:
        if v < 0: e += v * v
        if v > 85: e += (v - 85) ** 2
    for k in (3, 4):
        if abs(x[k]) > 75: e += (abs(x[k]) - 75) ** 2
    if np.linalg.norm(x[0:3]) > 60: e += (np.linalg.norm(x[0:3]) - 60) ** 2
    # the thumb clear of the forefinger's other joints and of the other fingers
    tps = [c[(0, 1)][0], c[(0, 2)][0], tip(c, 0)]
    for p in tps:
        for d in (1, 2, 3):
            pts = [c[(d, 0)][0], c[(d, 1)][0], c[(d, 2)][0], tip(c, d)]
            for k in range(3):
                for u in np.linspace(0, 1, 4):
                    q = pts[k] + (pts[k + 1] - pts[k]) * u
                    if d == 1 and k == 2: continue      # (that is where it presses, across the gap)
                    dd = np.linalg.norm(p - q)
                    if dd < 1.7: e += (1.7 - dd) ** 2 * 5
    return e


best = None
rng = np.random.default_rng(3)
for trial in range(40):
    x0 = np.concatenate([rng.normal(0, 25, 3), rng.uniform(-60, 10, 2), rng.uniform(20, 70, 3)])
    r = minimize(cost, x0, method='Nelder-Mead', options=dict(maxiter=20000, maxfev=30000, xatol=0.01, fatol=1e-8, adaptive=True))
    if best is None or r.fun < best.fun: best = r
x = best.x; c = fk(x); Q, side, pad, padn, it = parts(c)
print('GAP', GAP, 'cost', round(best.fun, 4), 'pad err', round(np.linalg.norm(pad - (Q + side * (RI + GAP + RT))), 3), 'facing', round(np.dot(padn, -side), 3))
dq = qrv(np.radians(x[0:3]))
print('CMC FQuat(%.6ff, %.6ff, %.6ff, %.6ff)' % tuple(dq), 'TH { %.3ff, %.3ff }' % (x[3], x[4]), 'IX { %.3ff, %.3ff, %.3ff }' % tuple(x[5:8]))
mid = (pad + Q + side * RI) / 2 * 0 + (pad - side * RT + Q + side * RI) / 2
print('hand-local: thumb pad', np.round(pad, 2), 'forefinger side', np.round(Q, 2), 'pinch point', np.round(mid, 3), 'across(thumb->fore)', np.round(-side, 3), 'fore tip', np.round(it, 2), 'thumb tip', np.round(tip(c, 0), 2))
np.save('key_%s.npy' % GAP, x)

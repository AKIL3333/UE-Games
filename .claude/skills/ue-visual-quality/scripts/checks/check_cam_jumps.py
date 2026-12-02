#!/usr/bin/env python3
"""Camera cuts and jumps in a filmed take.        python check_cam_jumps.py <take dir> [--no-png] [--v1] | --selftest
Reads <dir>/frames.csv (cam_x,cam_y,cam_z cm, cam_pitch,cam_yaw deg, cam_fov, cut, shot, cam_w m) and prints every cut (frame, time,
shot -> shot), every shot's length, the biggest UNFLAGGED frame-to-frame camera change, then CUTS_OK or CUTS_FAIL <reasons>.
Limits (same as the in-engine CAMERA_JUMP / SHOT_SHORT): move > max(0.6 m, 3 % of the focus distance = 0.07 x frame width), turn > 3 deg, FOV or frame
width change > 3 %, any shot < 1.0 s.  PNG pairs: mean absolute difference (grey, 480x270) above 3x the take's median with no cut
flag within one frame is listed as VISUAL_JUMP <frame> (the screenshot of a row can land one frame late, hence the +-1).
v2: a step over the limit is a CAMERA_JUMP only when it is also a spike against its own shot's neighbours
(score > SPIKE x the median score of the 3 steps either side); an over-limit step inside a smooth eased move (a fast crane,
a dodge, a long rack whose frame width follows the car) is listed as FAST_MOVE and does not fail (v1 counted 11-37
"jumps" per clip that were one smooth move each). --v1 restores the old rule. --selftest."""
import csv, math, os, sys
import numpy as np
from check_common import cam_basis
SPIKE = 2.5

def ang(p0, y0, p1, y1, r0=0.0, r1=0.0):
    # The trace of the relative rotation is 1 + 2*cos(angle).
    axes0, axes1 = cam_basis(p0, y0, r0), cam_basis(p1, y1, r1)
    trace = sum(float(np.dot(a, b)) for a, b in zip(axes0, axes1))
    return math.degrees(math.acos(max(-1.0, min(1.0, (trace - 1.0) / 2.0))))


def main():
    if "--selftest" in sys.argv: return selftest()
    d = sys.argv[1]; png = "--no-png" not in sys.argv; v1 = "--v1" in sys.argv
    rows = list(csv.DictReader(open(os.path.join(d, "frames.csv"))))
    if not rows or "cam_x" not in rows[0]: print("CUTS_FAIL no camera columns in frames.csv"); return 1
    fails = []; cuts = []; shots = []; worst = (0.0, -1, ""); jumps = []; steps = {}
    t = [float(r["video_s"]) for r in rows]; start = 0
    def f(r, k):
        try:
            value = float(r.get(k))
            return value if math.isfinite(value) else None
        except (TypeError, ValueError): return None
    required = ["cam_x", "cam_y", "cam_z", "cam_pitch", "cam_yaw", "cam_fov"]
    if "cam_roll" in rows[0]: required.append("cam_roll")
    for i, row in enumerate(rows):
        if row["shot"] == "none": continue
        missing = [column for column in required if f(row, column) is None]
        if missing:
            print(f"CUTS_FAIL missing camera data at frame {i}: {', '.join(missing)}")
            return 1
    if all(row["shot"] == "none" for row in rows):
        print("CUTS_FAIL no active camera frames")
        return 1
    for i, r in enumerate(rows):
        if i == 0: continue
        if r["cut"] == "1":
            cuts.append((i, t[i], rows[i - 1]["shot"], r["shot"])); shots.append((rows[start]["shot"], start, i, t[i] - t[start])); start = i; continue
        p, q = rows[i - 1], r
        if p["shot"] == "none" or q["shot"] == "none": continue
        mv = math.dist((f(p, "cam_x"), f(p, "cam_y"), f(p, "cam_z")), (f(q, "cam_x"), f(q, "cam_y"), f(q, "cam_z"))) / 100.0
        tu = ang(f(p, "cam_pitch"), f(p, "cam_yaw"), f(q, "cam_pitch"), f(q, "cam_yaw"),
                 f(p, "cam_roll") or 0.0, f(q, "cam_roll") or 0.0)
        w0, w1 = f(p, "cam_w") or 1.0, f(q, "cam_w") or 1.0; dw = abs(w1 - w0) / max(w0, 0.01)
        fv0, fv1 = f(p, "cam_fov") or 1.0, f(q, "cam_fov") or 1.0; dfov = abs(fv1 - fv0) / max(fv0, 0.01)
        lim = max(0.6, 0.07 * w1); score = max(mv / lim, tu / 3.0, dw / 0.03, dfov / 0.03)
        if score > worst[0]: worst = (score, i, f"move={mv:.3f}m turn={tu:.2f}deg width={dw*100:.2f}% fov={dfov*100:.2f}% shot={q['shot']}")
        steps[i] = (score, f"frame={i} t={t[i]:.2f} move={mv:.2f}m turn={tu:.2f}deg width={dw*100:.1f}% fov={dfov*100:.1f}% shot={q['shot']}")
    fast = []
    for i, (sc, txt) in sorted(steps.items()):
        if sc <= 1.0: continue
        nb = [steps[k][0] for k in range(i - 3, i + 4) if k != i and k in steps]      # cut frames are not in steps
        if v1 or not nb or sc > SPIKE * float(np.median(nb)): jumps.append("CAMERA_JUMP " + txt)
        else: fast.append("FAST_MOVE " + txt)
    shots.append((rows[start]["shot"], start, len(rows), t[-1] - t[start] + (t[1] - t[0] if len(t) > 1 else 0)))
    print(f"frames {len(rows)}  cuts {len(cuts)}  shots {len(shots)}")
    for i, tt, a, b in cuts: print(f"CUT frame={i} t={tt:.2f} {a} -> {b}")
    for n, a, b, ln in shots: print(f"SHOT {n:<8} frames {a}-{b - 1}  {ln:.2f}s" + ("   SHORT" if ln < 1.0 else ""))
    print(f"worst unflagged step: {worst[0]:.2f} of the limit at frame {worst[1]} ({worst[2]})")
    for j in jumps[:20]: print(j)
    if fast: print(f"fast smooth steps over the limit (not jumps): {len(fast)}"); [print(x) for x in fast[:10]]
    if jumps: fails.append(f"camera_jumps={len(jumps)}")
    short = [s for s in shots if s[3] < 1.0 and s[0] != "none"]      # 'none' = the first row(s) before the game's first camera
    if short: fails.append(f"short_shots={len(short)}")
    if png:
        import cv2
        cv2.setNumThreads(6)
        names = sorted(x for x in os.listdir(d) if x.startswith("f_") and x.endswith(".png"))
        diffs = []; prev = None
        for n in names:
            g = cv2.imread(os.path.join(d, n), cv2.IMREAD_GRAYSCALE)
            g = cv2.resize(g, (480, 270), interpolation=cv2.INTER_AREA).astype(np.float32)
            diffs.append(float(np.abs(g - prev).mean()) if prev is not None else 0.0); prev = g
        med = float(np.median(diffs[1:])) if len(diffs) > 1 else 0.0
        cutf = {c[0] for c in cuts}; vis = []
        for i, v in enumerate(diffs):
            if i and v > 3.0 * max(med, 0.05) and not ({i - 1, i, i + 1} & cutf): vis.append((i, v))
        print(f"png diff median {med:.2f}  visual jumps {len(vis)}")
        for i, v in vis[:40]: print(f"VISUAL_JUMP {i} t={i / 30.0:.2f} diff={v:.2f} ({v / max(med, 0.05):.1f}x median)")
        if vis: fails.append(f"visual_jumps={len(vis)}")
    print("CUTS_OK" if not fails else "CUTS_FAIL " + " ".join(fails))
    return 0 if not fails else 1

def selftest():
    import tempfile, subprocess, io, contextlib
    def take(pos, cuts=(), rolls=None):
        d = tempfile.mkdtemp(prefix="cc_st_")
        with open(os.path.join(d, "frames.csv"), "w", newline="") as fh:
            header = ["frame", "video_s", "cam_x", "cam_y", "cam_z", "cam_pitch", "cam_yaw", "cam_fov", "cut", "shot", "cam_w"]
            w = csv.writer(fh)
            w.writerow(header if rolls is None else header + ["cam_roll"])
            for i, (x, z) in enumerate(pos):
                row = [i, i / 60, x, 0, z, -10, 0, 60, int(i in cuts), "a" if i < 60 else "b", 10]
                w.writerow(row if rolls is None else row + [rolls[i]])
        out = io.StringIO()
        with contextlib.redirect_stdout(out): rc = main_args(d)
        return rc, out.getvalue()
    sm = lambda u: u * u * u * (u * (6 * u - 15) + 10)
    # a fast eased crane: 24 m up in 0.8 s (48 frames) inside shot b, peak ~0.94 m/frame > 0.6 m limit
    crane = [(i * 30.0, 200 + 2400 * sm(min(max((i - 70) / 48, 0), 1))) for i in range(150)]
    rc, o = take(crane, cuts=(60,)); assert rc == 0 and "FAST_MOVE" in o and "CAMERA_JUMP" not in o, o
    # a one-frame 1.5 m pop in a slow move
    pop = [(i * 30.0 + (150 if i >= 100 else 0), 200) for i in range(150)]
    rc, o = take(pop, cuts=(60,)); assert rc == 1 and "camera_jumps=1" in o, o
    steady = [(0, 200)] * 150
    rolls = [0] * len(steady)
    rolls[90] = 90
    rc, o = take(steady, cuts=(60,), rolls=rolls)
    assert rc == 1 and "camera_jumps=2" in o, o
    steady[90] = ("", 200)
    rc, o = take(steady, cuts=(60,))
    assert rc == 1 and "missing camera data at frame 90" in o, o
    print("check_cam_jumps PASS selftest (smooth fast crane = FAST_MOVE, not a jump; one-frame 1.5 m pop caught)")
    return 0


def main_args(d):
    old = sys.argv; sys.argv = [old[0], d, "--no-png"]
    try: return main()
    finally: sys.argv = old


if __name__ == "__main__": sys.exit(main())

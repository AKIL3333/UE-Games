#!/usr/bin/env python3
"""cam_framing.py (was cam_smooth.py in the game) <camlog dir | frames.csv> [--layout Tools/layout.json] [--code Source/.../CRLook.cpp]
Camera log check (ue-lighting-and-cinematics camera-motion-and-cuts s8, ue-visual-quality camera-and-cinematics s8).
Reads the -camlog frames.csv (frame,video_s,cam_x..z cm,cam_pitch,cam_yaw deg,cam_fov,cut,shot,cam_w,drone_x..z) and, per shot
(split at cut=1, the 3 frames after a cut skipped):
  jerk   = |second difference of the lens position| (cm/frame^2), flagged over 2 cm (earlier jolts were 7-14 cm)
  turn   = angular speed (deg/s) and angular acceleration (deg/s^2), flagged over 120 deg/s and 400 deg/s^2
  jitter = runs of >= 4 alternating-sign second differences over 0.3 cm
  solid  = lens inside a building footprint, under 0.3 m, within 1.0 m of a ring's tube, or within 1.5 m of the drone
  frame  = the drone (pos + 1 m) projected through the logged lens: share of frames inside the central 90 %
  steep  = frames looking down more than 40 degrees
  hidden = frames where a building footprint stands between the lens and the drone's eye
  cuts   = cuts in the log vs cut=true rows in the code's GCine table
Prints one line per shot and CAM_SMOOTH_OK or CAM_SMOOTH_FAIL <reasons>. --selftest proves the jerk flag fires on a known snap."""
import csv, json, math, os, re, sys

def load(path):
    if os.path.isdir(path): path = os.path.join(path, "frames.csv")
    return [r for r in csv.DictReader(open(path)) if r.get("cam_x")]

def proj(r, p, aspect=16 / 9):
    c = [float(r["cam_x"]), float(r["cam_y"]), float(r["cam_z"])]; pt, yw = math.radians(float(r["cam_pitch"])), math.radians(float(r["cam_yaw"]))
    f = (math.cos(pt) * math.cos(yw), math.cos(pt) * math.sin(yw), math.sin(pt)); rt = (-math.sin(yw), math.cos(yw), 0.0)
    up = (-math.sin(pt) * math.cos(yw), -math.sin(pt) * math.sin(yw), math.cos(pt))
    d = [p[i] - c[i] for i in range(3)]; z = sum(d[i] * f[i] for i in range(3))
    if z <= 1: return None
    th = math.tan(math.radians(float(r["cam_fov"])) / 2); tv = th / aspect
    return (.5 + .5 * sum(d[i] * rt[i] for i in range(3)) / z / th, .5 - .5 * sum(d[i] * up[i] for i in range(3)) / z / tv)

def in_solid(p, L, drone):
    if p[2] < 30: return "ground"
    for b in L.get("buildings", []):
        a = math.radians(b["yaw"]); dx, dy = p[0] / 100 - b["x"], p[1] / 100 - b["y"]
        lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        if abs(lx) < b["w"] / 2 and abs(ly) < b["d"] / 2 and p[2] / 100 < b["h"]: return b["id"]
    for g in L.get("rings", []):
        a = math.radians(g["yaw"]); d = [p[0] / 100 - g["x"], p[1] / 100 - g["y"], p[2] / 100 - g["z"]]
        ax = d[0] * math.cos(a) + d[1] * math.sin(a); rad = math.hypot(-d[0] * math.sin(a) + d[1] * math.cos(a), d[2])
        if math.hypot(ax, rad - g["r"]) < 1.0 + .18: return g["id"]
    if math.dist(p, drone) < 150: return "drone"
    return None

def blocked(a, b, L):
    for k in range(1, 20):
        p = [a[i] + (b[i] - a[i]) * k / 20 for i in range(3)]
        for bd in L.get("buildings", []):
            an = math.radians(bd["yaw"]); dx, dy = p[0] / 100 - bd["x"], p[1] / 100 - bd["y"]
            lx, ly = dx * math.cos(an) + dy * math.sin(an), -dx * math.sin(an) + dy * math.cos(an)
            if abs(lx) < bd["w"] / 2 and abs(ly) < bd["d"] / 2 and p[2] / 100 < bd["h"]: return True
    return False

def check(rows, L, code_cuts=None, out=print):
    fails = []; shots = []; cur = None
    for i, r in enumerate(rows):
        if r["cut"] == "1" or cur is None: cur = {"name": r["shot"], "rows": [], "start": i}; shots.append(cur)
        cur["rows"].append(r)
    log_cuts = sum(1 for i, r in enumerate(rows) if i > 0 and r["cut"] == "1")
    if code_cuts is not None:
        out("CUTS log=%d code=%d %s" % (log_cuts, code_cuts, "match" if log_cuts == code_cuts else "MISMATCH"))
        if log_cuts != code_cuts: fails.append("cut count %d vs code %d" % (log_cuts, code_cuts))
    for s in shots:
        R = s["rows"]; P = [(float(r["cam_x"]), float(r["cam_y"]), float(r["cam_z"])) for r in R]
        yaw = [float(r["cam_yaw"]) for r in R]; pit = [float(r["cam_pitch"]) for r in R]
        for k in range(1, len(yaw)): yaw[k] = yaw[k - 1] + ((yaw[k] - yaw[k - 1] + 180) % 360 - 180)
        jerk = (0.0, -1); spd = (0.0, -1); acc = (0.0, -1); alt = 0; run = 0; prev = None; solid = []; inside = 0; n = 0; steep = 0; hidden = 0
        for k in range(len(R)):
            dr = (float(R[k]["drone_x"]), float(R[k]["drone_y"]), float(R[k]["drone_z"]))
            hit = in_solid(P[k], L, dr)
            if hit: solid.append((int(R[k]["frame"]), hit))
            if pit[k] < -40: steep += 1
            eye = (dr[0], dr[1], dr[2] + 122)
            if L and blocked(P[k], eye, L): hidden += 1
            q = proj(R[k], eye); n += 1
            if q and .05 <= q[0] <= .95 and .05 <= q[1] <= .95: inside += 1
            if k < 3 + 2: continue                                         # skip the 3 frames after the cut (and the two a 2nd diff needs)
            d2 = [P[k][j] - 2 * P[k - 1][j] + P[k - 2][j] for j in range(3)]; m = math.sqrt(sum(x * x for x in d2))
            if m > jerk[0]: jerk = (m, int(R[k]["frame"]))
            w = math.hypot(yaw[k] - yaw[k - 1], pit[k] - pit[k - 1]) * 60
            a = math.hypot(yaw[k] - 2 * yaw[k - 1] + yaw[k - 2], pit[k] - 2 * pit[k - 1] + pit[k - 2]) * 3600
            if w > spd[0]: spd = (w, int(R[k]["frame"]))
            if a > acc[0]: acc = (a, int(R[k]["frame"]))
            sgn = (1 if d2[0] + d2[1] + d2[2] > 0 else -1) if m > .3 else 0
            run = run + 1 if sgn and prev and sgn == -prev else (1 if sgn else 0); prev = sgn
            if run >= 4: alt += 1
        fr = inside / max(1, n)
        out("SHOT %-10s f%-5s len=%5.2fs jerk=%.2fcm@%d turn=%.0fdeg/s@%d acc=%.0fdeg/s2@%d jitter=%d solid=%d steep=%d hidden=%d drone_in_frame=%.0f%%"
            % (s["name"], R[0]["frame"], len(R) / 60, jerk[0], jerk[1], spd[0], spd[1], acc[0], acc[1], alt, len(solid), steep, hidden, fr * 100))
        if jerk[0] > 2.0: fails.append("%s jerk %.1f cm at %d" % (s["name"], jerk[0], jerk[1]))
        if spd[0] > 120: fails.append("%s turn %.0f deg/s at %d" % (s["name"], spd[0], spd[1]))
        if acc[0] > 400: fails.append("%s turn accel %.0f deg/s2 at %d" % (s["name"], acc[0], acc[1]))
        if alt: fails.append("%s jitter x%d" % (s["name"], alt))
        if solid: fails.append("%s lens in %s at %d (+%d more)" % (s["name"], solid[0][1], solid[0][0], len(solid) - 1))
        if steep: fails.append("%s %d frames over 40 deg down" % (s["name"], steep))
        if hidden: fails.append("%s drone hidden by a building %d frames" % (s["name"], hidden))
        if len(R) < 60: fails.append("%s shorter than 1 s" % s["name"])
    out("CAM_SMOOTH_OK" if not fails else "CAM_SMOOTH_FAIL " + "; ".join(fails))
    return not fails

def code_cut_count(path):
    rows = re.findall(r'\{TEXT\("(\w+)"\),\s*[\d.]+f,\s*\d+,\s*(true|false)', open(path).read())
    return sum(1 for i, (_, c) in enumerate(rows) if i > 0 and c == "true")

def selftest():
    def row(i, x, cut="0"): return dict(frame=str(i), cam_x=str(x), cam_y="0", cam_z="500", cam_pitch="0", cam_yaw="0", cam_fov="60", cut=cut, shot="t", drone_x=str(x + 800), drone_y="0", drone_z="400")
    smooth = [row(i, i * 10.0, "1" if i == 0 else "0") for i in range(120)]
    assert check(smooth, {}, out=lambda s: None)
    snap = [dict(r) for r in smooth]; snap[60]["cam_x"] = str(float(snap[60]["cam_x"]) + 10)
    assert not check(snap, {}, out=lambda s: None)
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv: selftest(); sys.exit(0)
    a = sys.argv[1:]; lay = a[a.index("--layout") + 1] if "--layout" in a else None; code = a[a.index("--code") + 1] if "--code" in a else None
    L = json.load(open(lay)) if lay else {}
    sys.exit(0 if check(load(a[0]), L, code_cut_count(code) if code else None) else 1)

#!/usr/bin/env python3
"""Numerical framing for a test game's authored shots (shots-and-framing.md s6): grid-search lens positions, project the
subjects through the lens (16:9, horizontal FOV, letterbox-free), score against thirds and the 80 % box, print the best.
Usage: python3 cine_solve.py [shot]     (metres; mirrors CRLook.cpp's route and subjects)"""
import json, math, os, sys
L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout.json")))
K = L["route"]; T = [k["t"] for k in K]; P = [(k["x"], k["y"], k["z"]) for k in K]
def tan_(i):
    if K[i]["stop"] or i == 0 or i == len(K) - 1: return (0, 0, 0)
    return tuple((P[i + 1][j] - P[i - 1][j]) / (T[i + 1] - T[i - 1]) for j in range(3))
TN = [tan_(i) for i in range(len(K))]
def route(t):
    t = max(T[0], min(T[-1], t)); i = 0
    while i < len(T) - 2 and T[i + 1] <= t: i += 1
    d = T[i + 1] - T[i]; u = (t - T[i]) / d; u2, u3 = u * u, u * u * u
    return tuple((2*u3-3*u2+1)*P[i][j] + (u3-2*u2+u)*d*TN[i][j] + (-2*u3+3*u2)*P[i+1][j] + (u3-u2)*d*TN[i+1][j] for j in range(3))
TA = L["technicians"][0]; TB = L["technicians"][1]
def tech(tc, z): return (tc["x"], tc["y"], z)
def drone(t, dz=1.0): p = route(t); return (p[0], p[1], p[2] + dz)   # body centre ~1 m over the route point (crate + eye)
def proj(cam, look, fov, p):
    f = [look[i] - cam[i] for i in range(3)]; n = math.sqrt(sum(x * x for x in f)); f = [x / n for x in f]
    r = [-f[1], f[0], 0]; rn = math.hypot(r[0], r[1]) or 1; r = [r[0] / rn, r[1] / rn, 0]   # UE: right of +X is +Y
    u = [r[1]*f[2]-r[2]*f[1], r[2]*f[0]-r[0]*f[2], r[0]*f[1]-r[1]*f[0]]; u = [-x for x in u] if u[2] < 0 else u
    d = [p[i] - cam[i] for i in range(3)]; z = sum(d[i] * f[i] for i in range(3))
    if z <= .05: return None
    th = math.tan(math.radians(fov) / 2); tv = th * 9 / 16
    return (.5 + .5 * sum(d[i] * r[i] for i in range(3)) / z / th, .5 - .5 * sum(d[i] * u[i] for i in range(3)) / z / tv)
def aim(cam, subj, fov, sx, sy):
    """look point that puts subj at screen (sx, sy): yaw/pitch offsets (the rig in CRLook.cpp does the same)"""
    dx, dy, dz = (subj[i] - cam[i] for i in range(3)); yaw = math.atan2(dy, dx); pit = math.atan2(dz, math.hypot(dx, dy))
    th = math.tan(math.radians(fov) / 2); tv = th * 9 / 16
    yaw -= math.atan((sx - .5) * 2 * th); pit += math.atan((sy - .5) * 2 * tv)
    return (cam[0] + math.cos(pit) * math.cos(yaw), cam[1] + math.cos(pit) * math.sin(yaw), cam[2] + math.sin(pit))
def inside_bld(p, m=1.5):
    for b in L["buildings"]:
        a = math.radians(b["yaw"]); dx, dy = p[0] - b["x"], p[1] - b["y"]
        lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        if abs(lx) < b["w"] / 2 + m and abs(ly) < b["d"] / 2 + m and p[2] < b["h"] + m: return b["id"]
    return None

def mix(a, b, w): return tuple(a[i] + (b[i] - a[i]) * w for i in range(3))
def facing_off(tc, cam):
    a = math.degrees(math.atan2(cam[1] - tc["y"], cam[0] - tc["x"])); return abs((a - tc["yaw"] + 180) % 360 - 180)
def seg_blocked(a, b):
    for k in range(1, 20):
        if inside_bld(mix(a, b, k / 20), .3): return True
    return False
def seg_dist(a, b, p):
    d = [b[i] - a[i] for i in range(3)]; t = max(0, min(1, sum((p[i] - a[i]) * d[i] for i in range(3)) / max(1e-9, sum(x * x for x in d))))
    return math.dist(mix(a, b, t), p)
PA = L["pads"][0]; PB = L["pads"][1]
def eye(t): p = route(t); return (p[0], p[1], p[2] + 1.22)      # the drone's eye-sphere centre (r ~0.75 m)
def dpts(t): c = eye(t); return [c, (c[0], c[1], c[2] + .8), (c[0], c[1], c[2] - 1.2)]
# kind "ots": over the parked drone onto the technician's face; "group": both in a box; "follow": the drone moving, tech optional
SHOTS = {
 "title": dict(anc=(0, -2.5), subj=lambda t: (0, -2.5, 1.1), sx=.76, sy=.56, fov=50, ts=[0, 4], tech=TA, kind="group", box=(.64, .08, .96, .92), d=(9, 18), h=(1.5, 5), daz=8, dd=0),
 "send_off": dict(anc=(0, 0), subj=lambda t: tech(TA, 1.6), sx=.66, sy=.36, fov=40, ts=[4, 6.6], tech=TA, kind="ots", d=(3.5, 7), h=(1.5, 2.4), daz=0, dd=-.5),
 "landing": dict(anc=(TB["x"], TB["y"]), subj=lambda t: mix(eye(t), tech(TB, 1.6), .3), sx=.5, sy=.42, fov=55, ts=[41, 42.5, 43.5, 44.5, 45.5, 46.9], tech=TB, kind="follow", d=(4, 16), h=(1.2, 3), daz=0, dd=-1, face=180),
 "receive": dict(anc=(PB["x"], PB["y"]), subj=lambda t: tech(TB, 1.6), sx=.66, sy=.36, fov=40, ts=[47, 50], tech=TB, kind="ots", d=(3.5, 7), h=(1.5, 2.4), daz=0, dd=-.5),
 "result": dict(anc=((TB["x"] + PB["x"]) / 2, (TB["y"] + PB["y"]) / 2), subj=lambda t: ((TB["x"] + PB["x"]) / 2, (TB["y"] + PB["y"]) / 2, 1.1), sx=.83, sy=.58, fov=45, ts=[50, 54], tech=TB, kind="group", box=(.71, .1, .93, .9), d=(10, 20), h=(2, 5), daz=8, dd=0),
}
def ev(name, az, dist, h):
    S = SHOTS[name]; worst = 0.0; out = []; t0, t1 = S["ts"][0], S["ts"][-1]; tc = S["tech"]
    for t in S["ts"]:
        u = (t - t0) / max(1e-6, t1 - t0); u = u * u * u * (u * (6 * u - 15) + 10)
        a = math.radians(az + S["daz"] * u); dd = dist + S["dd"] * u
        cam = (S["anc"][0] + dd * math.cos(a), S["anc"][1] + dd * math.sin(a), h)
        if inside_bld(cam, 3) or any(math.dist(cam[:2], (l["x"], l["y"])) < 2 for l in L["lamps"]): return 1e9, ["solid"]
        look = aim(cam, S["subj"](t), S["fov"], S["sx"], S["sy"]); P = lambda p: proj(cam, look, S["fov"], p)
        th, tf = tech(tc, 1.75), tech(tc, 0); dr = dpts(t)
        if any(P(p) is None for p in [th, tf] + dr[:1]): return 1e9, ["behind"]
        if seg_blocked(cam, th) or seg_blocked(cam, dr[0]): return 1e9, ["occluded"]
        if math.dist(cam, dr[0]) < 2.5: return 1e9, ["near drone"]
        if S["kind"] == "group":
            x0, y0, x1, y1 = S["box"]
            for p in [th, tf] + dr:
                q = P(p); worst = max(worst, x0 - q[0], q[0] - x1, y0 - q[1], q[1] - y1)
        else:
            for p in [th, tf]:
                q = P(p); worst = max(worst, .06 - q[0], q[0] - .94, .04 - q[1], q[1] - .96)
            q = P(dr[0])
            if S["kind"] == "ots":
                worst = max(worst, .1 - q[0], q[0] - .4, .2 - q[1], q[1] - .85)
                if seg_dist(cam, th, dr[0]) < .95: worst = max(worst, .5)
            else:
                worst = max(worst, .1 - q[0], q[0] - .9, .1 - q[1], q[1] - .85)
        out.append("t%.1f tech%.2f,%.2f drone%.2f,%.2f" % ((t,) + P(th) + P(dr[0])))
        off = facing_off(tc, cam); worst = max(worst, (off - S.get("face", 50)) / 100)
        out.append("face%.0f" % off)
    return worst, out

# ======================================================================== the staged shot table, read from the code
# Parses GCine and GFg from CRLook.cpp (so the check is the code, not a copy), rebuilds every lens the way CameraTick does and
# checks each shot with real bounds: the drone a 1.5 m sphere over its crate (7 points), a technician a 1.8 m column, every
# footprint, lamp column, ring tube, technician and foreground prop. Followers and springs are taken as settled
# (the camlog + cam_smooth.py check the real motion).
#   cine_solve.py table                      every shot: OK or its problems, cut count in code
#   cine_solve.py fg <shot> <t> <sx> <depth>  ground point for a foreground prop at screen x sx, depth m from the lens
#   cine_solve.py <wave|flyby|lift_off|landing> x0:x1:dx y0:y1:dy h0:h1:dh   grid search for a world-anchored lens
import re
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Source", "GameCore", "Private", "CRLook.cpp")
F_CINE = "name t0 rig cut anc az0 az1 d0 d1 h0 h1 fov subj sx sy glide ax ay lx ly lz move".split()
F_FG = "shot mesh x y yaw scale r h".split()
def _rows(body, n):
    out = []
    for m in re.finditer(r"\{(TEXT\(\"[^\"]*\"\)[^{}]*)\}", body):
        vals = [v.strip() for v in re.split(r",(?![^(]*\))", m.group(1))]
        vals = [re.sub(r'TEXT\("([^"]*)"\)', r"\1", v) for v in vals]
        vals = [v == "true" if v in ("true", "false") else (float(v.rstrip("f")) if re.match(r"^-?[\d.]+f?$", v) else v) for v in vals]
        if len(vals) == n: out.append(vals)
    return out
def load_table(src=SRC):
    s = open(src, encoding="utf-8").read()
    cine = s[s.index("const FCine GCine[] = {"):]; cine = cine[:cine.index("};")]
    fg = s[s.index("const FFg GFg[] = {"):]; fg = fg[:fg.index("};")]
    return [dict(zip(F_CINE, r)) for r in _rows(cine, len(F_CINE))], [dict(zip(F_FG, r)) for r in _rows(fg, len(F_FG))]
# chase rigs in metres (GChase, GWhip, GLead in CRLook.cpp)
CHASE = dict(back=7, side=0, up=1.6, ahead=4, lookup=.4, fov=70); WHIP = dict(back=5.5, side=1.5, up=1.0, ahead=4, lookup=.3, fov=65)
LEAD = dict(back=-8, side=2.5, up=.6, fov=60)                                 # rig 3: ahead of the drone, looking back at it
NEEDS = {"title": "DA", "send_off": "dA", "lift_off": "Da", "landing": "DbP", "receive": "dBC", "result": "DB"}   # else "D"
PADB_Z = .35
MARGIN = float(os.environ.get("CINE_MARGIN", "1.0"))           # metres past a footprint a sight line must keep (art overhang)
def heading(t): a, b = route(t - .15), route(t + .15); return math.atan2(b[1] - a[1], b[0] - a[0])
def drone_pts(t): c = eye(t); return [c, (c[0], c[1], c[2] + .75), (c[0], c[1], c[2] - 1.1)] + [(c[0] + dx, c[1] + dy, c[2]) for dx, dy in ((.7, 0), (-.7, 0), (0, .7), (0, -.7))]
def tech_pts(k): tc = TA if k == "A" else TB; return [tech(tc, 1.7), tech(tc, 1.2), tech(tc, .1)]
def padb_rim(): return [(PB["x"] + 4 * math.cos(a / 4 * math.pi), PB["y"] + 4 * math.sin(a / 4 * math.pi), PADB_Z) for a in range(8)]
def sub(a, b): return tuple(a[i] - b[i] for i in range(3))
def add(a, b): return tuple(a[i] + b[i] for i in range(3))
def norm(a): n = math.sqrt(sum(x * x for x in a)) or 1; return tuple(x / n for x in a)
def anchor(S):
    k = int(S["anc"])
    return {0: ((PA["x"] + TA["x"]) / 2, (PA["y"] + TA["y"]) / 2), 1: (TA["x"], TA["y"]), 2: (PA["x"], PA["y"]), 3: (PB["x"], PB["y"]),
            4: (TB["x"], TB["y"]), 5: ((PB["x"] + TB["x"]) / 2, (PB["y"] + TB["y"]) / 2)}.get(k, (S["ax"], S["ay"]))
def subject(S, t):
    k = int(S["subj"]); dr = drone(t); parked = (dr[0], dr[1], dr[2] - .15); hA, hB = tech(TA, 1.6), tech(TB, 1.6); a = anchor(S)
    return {0: (a[0], a[1], 1.1), 1: mix(hA, parked, .45), 3: mix(dr, hB, .3), 4: mix(hB, parked, .45), 5: (a[0], a[1], 1.1), 6: hA, 7: hB,
            8: (S["lx"], S["ly"], S["lz"]), 9: mix(dr, (PB["x"], PB["y"], .8), .15 + .35 * smoother((t - S["t0"]) / 3.5))}.get(k, dr)
def smoother(u): u = max(0, min(1, u)); return u * u * u * (u * (6 * u - 15) + 10)
WAVE_DOLLY = .17   # CRLook.cpp WaveDolly: the locked-off wave lens pushes toward its look point
def pose(S, t, nxt):
    """lens position, look point, horizontal fov at time t (CameraTick's maths, glide onto the chase pose included)"""
    rig = int(S["rig"])
    if rig in (1, 2, 3):
        R = CHASE if rig == 1 else WHIP if rig == 2 else LEAD; h = heading(t); f = (math.cos(h), math.sin(h)); r = (-math.sin(h), math.cos(h)); d = route(t)
        pos = (d[0] - f[0] * R["back"] + r[0] * R["side"], d[1] - f[1] * R["back"] + r[1] * R["side"], d[2] + R["up"])
        if rig == 2: hl = heading(t + .5); f = (math.cos(hl), math.sin(hl))   # whip lead: the look runs 0.5 s ahead on the route
        look = eye(t) if rig == 3 else (d[0] + f[0] * R["ahead"], d[1] + f[1] * R["ahead"], d[2] + R["lookup"])
        return pos, look, R["fov"]
    u = smoother((t - S["t0"]) / max(1e-6, (nxt - S["t0"]) * (.75 if S.get("move") == "crane-down" else 1)))   # CRLook.cpp MoveU
    a = math.radians(S["az0"] + (S["az1"] - S["az0"]) * u); dd = S["d0"] + (S["d1"] - S["d0"]) * u; A = anchor(S)
    pos = (A[0] + dd * math.cos(a), A[1] + dd * math.sin(a), S["h0"] + (S["h1"] - S["h0"]) * u)
    if int(S["subj"]) == 8 and S.get("move") == "push-in": pos = mix(pos, (S["lx"], S["ly"], S["lz"]), WAVE_DOLLY * u)
    fov = S["fov"] + (38 - S["fov"]) * (1 - smoother((t - S["t0"]) / 3.5)) if S.get("move") == "crane-down" else S["fov"]   # CRLook.cpp MoveFov
    look = aim(pos, subject(S, t), fov, S["sx"], S["sy"])
    if S["glide"] >= 0 and t > S["glide"]:
        w = (t - S["glide"]) / (nxt - S["glide"]); w = w * w * w * (w * (6 * w - 15) + 10); cp, cl, cf = pose(dict(rig=1), t, nxt)
        d0 = norm(sub(look, pos)); d1 = norm(sub(cl, cp)); pos = mix(pos, cp, w); look = add(pos, norm(mix(d0, d1, w))); fov = fov + (cf - fov) * w
    return pos, look, fov
def col_hit(a, b, x, y, r, h):
    """segment a->b passes within r (2D) of the vertical column at (x, y) below height h (ends excluded)"""
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
    s = 0 if L2 < 1e-9 else max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L2))
    p = mix(a, b, s); return math.hypot(p[0] - x, p[1] - y) < r and 0 <= p[2] <= h and .02 < s < .98
def ring_hit(a, b):
    for R in L["rings"]:
        c = (R["x"], R["y"], R["z"]); n = (math.cos(math.radians(R["yaw"])), math.sin(math.radians(R["yaw"])), 0)
        if seg_dist(a, b, c) > R["r"] + 1: continue
        for k in range(1, 120):
            p = sub(mix(a, b, k / 120), c); dp = sum(p[i] * n[i] for i in range(3)); rad = math.sqrt(max(0, sum(x * x for x in p) - dp * dp))
            if math.hypot(rad - R["r"], dp) < .35: return R["id"]
    return None
def blocker(a, b, fg, skip=""):
    for k in range(1, 60):                                                   # 1 m: the art's corner columns and roof kit stand past the footprint (s1 stills)
        bid = inside_bld(mix(a, b, k / 60), MARGIN)
        if bid: return bid
    for l in L["lamps"]:
        if col_hit(a, b, l["x"], l["y"], .9, l["h"]): return l["id"]        # s6: the lamp column art reads ~1 m wide (flyby first still)
    for k, tc in (("A", TA), ("B", TB)):
        if k != skip and col_hit(a, b, tc["x"], tc["y"], .3, 1.8): return "tech" + k
    for p in fg:
        if col_hit(a, b, p["x"], p["y"], p["r"], p["h"]): return "fg:" + p["mesh"]
    return ring_hit(a, b)
def lens_in_solid(pos, fg):
    b = inside_bld(pos, 1.0)
    if b: return "lens in " + b
    for l in L["lamps"]:
        if math.dist(pos[:2], (l["x"], l["y"])) < 4.0 and pos[2] < l["h"] + .5: return "lens at " + l["id"]   # s4: a column 2.5 m off filled 40 % of a 60 deg frame
    for p in fg:
        if math.dist(pos[:2], (p["x"], p["y"])) < p["r"] + .4 and pos[2] < p["h"] + .3: return "lens in fg " + p["mesh"]
    for R in L["rings"]:                                                   # within 1 m of the ring's tube (through the hole is fine)
        p = sub(pos, (R["x"], R["y"], R["z"])); n = (math.cos(math.radians(R["yaw"])), math.sin(math.radians(R["yaw"])), 0); dp = sum(p[i] * n[i] for i in range(3))
        if math.hypot(math.sqrt(max(0, sum(x * x for x in p) - dp * dp)) - R["r"], dp) < 1.0: return "lens at " + R["id"]
    if pos[2] < .3: return "lens under ground"
    return None
def in_frame(q, m=0.0): return q is not None and m <= q[0] <= 1 - m and m <= q[1] <= 1 - m
def check_shot(S, nxt, fg, step=.25):
    """problems over the shot (sampled every step s): subject hidden or out of frame, lens in a solid; first time each"""
    probs = {}; need = NEEDS.get(S["name"], "D"); t = S["t0"] + .02; st = dict(dmin=1e9)
    while t < nxt - .01:
        pos, look, fov = pose(S, t, nxt); P = lambda p: proj(pos, look, fov, p)
        e = lens_in_solid(pos, fg)
        if e: probs.setdefault(e, t)
        dp = drone_pts(t); st["dmin"] = min(st["dmin"], math.dist(pos, dp[0]))
        if not all(in_frame(P(p)) for p in (dp if "D" in need else dp[:1])): probs.setdefault("drone out of frame", t)
        for p in dp[:3]:
            b = blocker(pos, p, fg)
            if b: probs.setdefault("drone hidden by " + b, t); break
        for k in "AB":
            if S.get("move") == "crane-down" and t < S["t0"] + 3: continue   # the landing opens long on the drone, the widening reveals tech B by +3 s
            if k in need or (k.lower() in need and not (S["glide"] >= 0 and t > S["glide"])):   # lower case: a foreground figure, head and chest only, until a glide
                if not all(in_frame(P(p)) for p in (tech_pts(k) if k in need else tech_pts(k)[:2])): probs.setdefault("tech%s out of frame" % k, t)
                b = blocker(pos, tech_pts(k)[0], fg, skip=k)
                if b: probs.setdefault("tech%s head hidden by %s" % (k, b), t)
        if "C" in need and not all(in_frame(P((PB["x"] + dx, PB["y"] + dy, PADB_Z)), .02) for dx, dy in ((1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5))): probs.setdefault("crate room (pad B centre +-1.5 m) out of frame", t)
        if "P" in need and t > 45 and not all(in_frame(P(p), .02) for p in padb_rim()): probs.setdefault("pad B rim out of frame", t)
        t += step
    return probs, st
def table_report(src=SRC):
    rows, fg = load_table(src); cuts = sum(1 for i, r in enumerate(rows) if i and r["cut"]); bad = 0
    print("shots %d cuts_in_code %d fg_props %d" % (len(rows), cuts, len(fg)))
    for i, S in enumerate(rows):
        nxt = rows[i + 1]["t0"] if i + 1 < len(rows) else 54.0; mine = [p for p in fg if p["shot"] == S["name"]]
        probs, st = check_shot(S, nxt, fg); bad += bool(probs)
        print("%-11s %5.1f-%5.1f rig%d %-24s fg%d drone_min %5.1f m  %s" % (S["name"], S["t0"], nxt, S["rig"], S["move"], len(mine), st["dmin"],
              "OK" if not probs else "; ".join("%s @%.2f" % kv for kv in probs.items())))
        if S["name"] == "wave": print("   wave: fixtures seen %d, their dying spread %.2f s" % wave_score(S, nxt, fg), "wall share %.2f" % wall_share(S, 26, nxt))
    print("CINE_TABLE_OK" if not bad else "CINE_TABLE_FAIL %d" % bad); return bad
def fg_point(S, t, nxt, sx, depth):
    """ground point that sits at screen x = sx, depth m in front of the lens (a foreground prop for this lens)"""
    pos, look, fov = pose(S, t, nxt); f = norm((look[0] - pos[0], look[1] - pos[1], 0)); r = (-f[1], f[0], 0)
    off = (sx - .5) * 2 * math.tan(math.radians(fov) / 2) * depth
    return (round(pos[0] + f[0] * depth + r[0] * off, 2), round(pos[1] + f[1] * depth + r[1] * off, 2), "yaw_to_lens %.0f" % math.degrees(math.atan2(-f[1], -f[0])))
_S = [route(k / 20) for k in range(0, 54 * 20 + 1)]; _A = [0.0]
for _a, _b in zip(_S, _S[1:]): _A.append(_A[-1] + math.dist(_a[:2], _b[:2]))
def ufrac(p): i = min(range(len(_S)), key=lambda k: (_S[k][0] - p[0]) ** 2 + (_S[k][1] - p[1]) ** 2); return _A[i] / _A[-1]
def fixtures(pos):
    """powered fixtures as seen from pos: lamp heads, and each building's window face toward the lens (1 m out of its wall, at 0.3/0.6 h)"""
    out = [(l["x"], l["y"], l["h"] - .3, l["id"]) for l in L["lamps"]]
    for b in L["buildings"]:
        a = math.radians(b["yaw"]); dx, dy = pos[0] - b["x"], pos[1] - b["y"]; lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        k = min(b["w"] / 2 / max(1e-6, abs(lx)), b["d"] / 2 / max(1e-6, abs(ly))) + 1 / max(1e-6, math.hypot(lx, ly))
        for fz in (.3, .6): out.append((b["x"] + dx * k, b["y"] + dy * k, b["h"] * fz, b["id"]))
    return out
def wave_score(S, nxt, fg):
    """powered fixtures the locked-off lens sees (in frame, unoccluded) and the spread of their dying times (the game's PowerAt)"""
    pos, look, fov = pose(S, 26.0, nxt); seen = {}
    for x, y, z, fid in fixtures(pos):
        p = (x, y, z)
        if in_frame(proj(pos, look, fov, p), .04) and blocker(pos, p, fg) is None: seen[fid] = 26 + 2 * ufrac(p)
    v = list(seen.values()); return len(v), (max(v) - min(v) if v else 0)
def search(name, xs, ys, hs, score, src=SRC):
    rows, fg = load_table(src); i = [r["name"] for r in rows].index(name); S = dict(rows[i]); nxt = rows[i + 1]["t0"] if i + 1 < len(rows) else 54.0
    dh = S["h1"] - S["h0"]; best = []
    for x in xs:
        for y in ys:
            for h in hs:
                for lx in ([120, 150, 180] if name == "wave" else [None]):   # the locked-off wave lens: its look point along the route too
                    if lx is not None: q = min(_S, key=lambda p: abs(p[0] - lx)); S.update(lx=q[0], ly=q[1], lz=6.0)
                    S.update(ax=x, ay=y, h0=h, h1=h + dh)
                    probs, st = check_shot(S, nxt, fg, .5)
                    if not probs: best.append((score(S, nxt, fg, st), x, y, h, S["lx"], S["ly"]))
    best.sort(); return best[:6]
def wall_share(S, t, nxt, near=30.0):
    """share of the frame (8x5 rays) that hits a footprint within near m: a wall filling the frame (s1 wave still)"""
    pos, look, fov = pose(S, t, nxt); f = norm(sub(look, pos)); r = norm((-f[1], f[0], 0)); u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    u = u if u[2] > 0 else tuple(-x for x in u); th = math.tan(math.radians(fov) / 2); tv = th * 9 / 16; hit = 0
    for i in range(8):
        for j in range(5):
            d = norm(tuple(f[k] + r[k] * ((i + .5) / 4 - 1) * th + u[k] * (1 - (j + .5) / 2.5) * tv for k in range(3)))
            hit += any(inside_bld(add(pos, tuple(c * s for c in d)), .5) for s in range(2, int(near), 2))
    return hit / 40
def score_wave(S, nxt, fg, st): n, spread = wave_score(S, nxt, fg); return -(n + 8 * spread) + max(0, st["dmin"] - 35) * .3 + 20 * max(0, wall_share(S, 26, nxt) - .1)
def score_flyby(S, nxt, fg, st):
    lat = min(math.dist((S["ax"], S["ay"]), p[:2]) for p in _S[17 * 20:22 * 20])      # never right under the route (the aim would flip)
    return abs(st["dmin"] - 10) + max(0, 7 - lat) * 2
def score_fg_tech(k):
    tc = TA if k == "A" else TB
    def f(S, nxt, fg, st):
        pos, look, fov = pose(S, S["t0"] + .1, nxt); q = proj(pos, look, fov, tech_pts(k)[0])
        return abs(q[0] - .22) * 4 + abs(math.dist(pos[:2], (tc["x"], tc["y"])) - 3) + abs(st["dmin"] - 9) * .1 if q else 99
    return f
if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "round1":
        for n in a[1:] or list(SHOTS):
            S = SHOTS[n]; best = []
            for az in range(0, 360, 5):
                for i in range(9):
                    d = S["d"][0] + (S["d"][1] - S["d"][0]) * i / 8
                    for j in range(4):
                        h = S["h"][0] + (S["h"][1] - S["h"][0]) * j / 3; w, o = ev(n, az, d, h)
                        best.append((w + abs(d - sum(S["d"]) / 2) * .002, az, round(d, 2), round(h, 2), o))
            best.sort(key=lambda r: r[0])
            for r in best[:3]: print(n, "score %.3f az %d d %.2f h %.2f" % r[:4], " ".join(r[4][:4]))
        sys.exit()
    if not a or a[0] == "table": sys.exit(1 if table_report() else 0)
    if a[0] == "fg":
        rows, _ = load_table(); i = [r["name"] for r in rows].index(a[1]); nx = rows[i + 1]["t0"] if i + 1 < len(rows) else 54.0
        print(fg_point(rows[i], float(a[2]), nx, float(a[3]), float(a[4]))); sys.exit()
    if a[0] == "why":                                                         # why <shot> x y h: the problems for one world lens
        rows, fg = load_table(); i = [r["name"] for r in rows].index(a[1]); S = dict(rows[i]); nx = rows[i + 1]["t0"] if i + 1 < len(rows) else 54.0
        S.update(ax=float(a[2]), ay=float(a[3]), h1=float(a[4]) + S["h1"] - S["h0"], h0=float(a[4])); print(check_shot(S, nx, fg)); sys.exit()
    rng = lambda lo, hi, st: [lo + st * k for k in range(int(round((hi - lo) / st)) + 1)]
    xs, ys, hs = (rng(*map(float, v.split(":"))) for v in a[1:4])
    sc = {"wave": score_wave, "flyby": score_flyby, "lift_off": score_fg_tech("A"), "landing": score_fg_tech("B")}[a[0]]
    for r in search(a[0], xs, ys, hs, sc): print(a[0], "score %.2f ax %.1f ay %.1f h0 %.1f lx %.1f ly %.1f" % r)

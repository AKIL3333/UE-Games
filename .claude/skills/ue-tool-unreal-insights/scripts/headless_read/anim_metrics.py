#!/usr/bin/env python3
"""anim_metrics.py <anim.csv> [foot_l foot_r]: foot slide and pose pops from an Animation Insights trace read headless
(UCRTraceRead.ReadAnim: P rows = world bone positions per traced pose, T rows = tick records: clip, blend weight).
Game time = trace time aligned on tech A's first Interact tick record (5.2 s on the test game's timeline). Fixed step 60 fps."""
import csv, sys, math, collections
f = sys.argv[1]; FL, FR = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (None, None)
csv.field_size_limit(1 << 30)
P = collections.defaultdict(list); T = collections.defaultdict(list)
for r in csv.DictReader(open(f)):
    if r["kind"] == "P":
        b = [tuple(map(float, s.split())) for s in r["a"].split(";") if s.strip()]
        P[r["comp"]].append((float(r["time"]), float(r["yaw"]), b))
    else:
        T[r["comp"]].append((float(r["time"]), r["a"], float(r["b"]), float(r["c"])))
TECH = {"A": (0.0, -500.0), "B": (28941.7, 3691.3)}
who = {}
for c, poses in P.items():
    x, y, _ = poses[len(poses) // 2][2][0]   # the first traced pose is before placement (identity transform)
    for k, (tx, ty) in TECH.items():
        if math.hypot(x - tx, y - ty) < 150: who[k] = c
assert "A" in who and "B" in who, ("techs not found", {c: p[0][2][0] for c, p in P.items()})
if FL is None:   # the two lowest bones at rest are the feet (toes excluded by taking the ankle-height pair)
    b0 = P[who["A"]][10][2]; FL, FR = sorted(range(len(b0)), key=lambda i: b0[i][2])[:2]
ia = [t for t, a, w, pt in sorted(T[who["A"]]) if a.startswith("Interact") and w > 0]
off = (ia[0] - 5.2) if ia else 0.0
print("ALIGN tech A first Interact at trace %.3f s -> offset %.3f; feet bones %d %d" % (ia[0] if ia else -1, off, FL, FR))
WIN = {"A": (4.0, 12.0), "B": (40.5, 50.0)}
SW = {"A": (5.2, 7.2), "B": (47.0, 49.0)}
out = {}
for k, c in sorted(who.items()):
    ps = sorted(P[c]); lo, hi = WIN[k]
    ps = [(t - off, yw, b) for t, yw, b in ps if lo - .05 <= t - off <= hi + .05]
    res = {"poses": len(ps), "yaw_range": max(p[1] for p in ps) - min(p[1] for p in ps)}
    for name, bi in (("foot_l", FL), ("foot_r", FR)):
        zmin = min(p[2][bi][2] for p in ps)
        slide = peak = 0.0; planted = 0
        for (t0, _, b0), (t1, _, b1) in zip(ps, ps[1:]):
            if b0[bi][2] < zmin + 2.5 and b1[bi][2] < zmin + 2.5:
                d = math.hypot(b1[bi][0] - b0[bi][0], b1[bi][1] - b0[bi][1]); slide += d; planted += 1
                peak = max(peak, d / max(t1 - t0, 1e-3))
        res[name] = (round(slide, 1), round(peak, 1), planted)
    # pose pops: the largest per-frame move of any bone near each clip switch vs the run outside the switches
    def jump(i):
        (t0, _, b0), (t1, _, b1) = ps[i], ps[i + 1]
        return max(math.dist(p, q) for p, q in zip(b0, b1))
    near = lambda t: any(abs(t - s) < .5 for s in SW[k])
    js = [(ps[i][0], jump(i)) for i in range(len(ps) - 1)]
    sw = [j for t, j in js if near(t)]; el = sorted(j for t, j in js if not near(t))
    res["pop_switch_max_cm"] = round(max(sw), 2) if sw else None
    res["move_p99_elsewhere_cm"] = round(el[int(.99 * (len(el) - 1))], 2) if el else None
    res["switch_detail"] = []
    for s in SW[k]:
        w = [(round(t, 3), round(j, 2)) for t, j in js if abs(t - s) < .5]
        res["switch_detail"].append((s, max(w, key=lambda x: x[1]) if w else None))
    # blend weights around each switch, from the tick records
    tr = sorted((t - off, a, wgt) for t, a, wgt, pt in T[c])
    for s in SW[k]:
        rows = [r for r in tr if s - .05 <= r[0] <= s + .45]
        byt = collections.defaultdict(dict)
        for t, a, wgt in rows: byt[round(t, 3)][a] = round(wgt, 2)
        res["weights_%.1f" % s] = [(t, d) for t, d in sorted(byt.items())][::5]
    out[k] = res
for k, r in out.items():
    print("TECH", k, {x: r[x] for x in ("poses", "yaw_range", "foot_l", "foot_r", "pop_switch_max_cm", "move_p99_elsewhere_cm")})
    print("  switches", r["switch_detail"])
    for x in r:
        if x.startswith("weights_"): print("  ", x, r[x][:6])
print("FOOTSLIDE_SUM_CM", sum(out[k][f][0] for k in out for f in ("foot_l", "foot_r")))

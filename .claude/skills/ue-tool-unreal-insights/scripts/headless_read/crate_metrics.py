#!/usr/bin/env python3
"""crate_metrics.py <play log> [more play logs...]: the parcel drop (CR_CRATE per-frame lines) as numbers: drop height, impact,
bounce, penetration/tunnelling, settle (sleep) time, jitter after sleep, and run-to-run spread of the rest pose."""
import re, sys, math
DECK = 35.0
def load(f):
    rel = None; rows = []
    for l in open(f, errors="ignore"):
        if "CR_CRATE_RELEASE" in l: rel = dict(re.findall(r"(\w+)=([-\d.]+)", l.split("CR_CRATE_RELEASE")[1]))
        elif "CR_CRATE " in l: rows.append({k: float(v) for k, v in re.findall(r"(\w+)=([-\d.]+)", l.split("CR_CRATE ")[1])})
    return rel, rows
rest = []
for f in sys.argv[1:]:
    rel, R = load(f); hz = float(rel["half_z"])
    imp = next(i for i in range(1, len(R)) if R[i]["vz"] > R[i - 1]["vz"] + 50)            # the frame the fall stops
    sl = next((i for i in range(len(R)) if R[i]["awake"] == 0), None)
    after = R[imp:]
    bounce_v = max(r["vz"] for r in after); bounce_h = max(r["z"] for r in after) - R[-1]["z"]
    pen = DECK - min(r["z"] - hz for r in R)                                                   # > 0: the centre-height box bottom went under the deck
    jit = max((math.sqrt(r["vx"] ** 2 + r["vy"] ** 2 + r["vz"] ** 2) for r in R[sl:]), default=None) if sl is not None else None
    drift = max((math.dist((r["x"], r["y"], r["z"]), (R[sl]["x"], R[sl]["y"], R[sl]["z"])) for r in R[sl:]), default=None) if sl is not None else None
    tilt = max(abs(r["pitch"]) + abs(r["roll"]) for r in after)
    print("CRATE %s: drop_h=%.1f cm (bottom over deck) impact t=%.3f v=%.0f cm/s | bounce vz_max=%.1f cm/s rebound=%.2f cm | "
          "max tilt after impact %.1f deg | box-bottom min vs deck %.2f cm (tunnel=%s) | asleep t=%s (%.2f s after impact, %s before 47.0) | "
          "after sleep: |v| max=%s drift=%s cm | rest z-half-deck=%.2f cm, xy=(%.2f,%.2f) pitch=%.2f roll=%.2f" % (
        f.split("/")[-1], R[0]["z"] - hz - DECK, R[imp]["t"], R[imp - 1]["vz"], bounce_v, bounce_h, tilt, -pen, "YES" if R and min(r["z"] for r in R) < DECK else "no",
        R[sl]["t"] if sl is not None else "never", (R[sl]["t"] - R[imp]["t"]) if sl is not None else -1, "yes" if sl is not None and R[sl]["t"] < 47.0 else "NO",
        jit, drift, R[-1]["z"] - hz - DECK, R[-1]["x"], R[-1]["y"], R[-1]["pitch"], R[-1]["roll"]))
    rest.append((R[-1]["x"], R[-1]["y"], R[-1]["z"]))
if len(rest) > 1:
    print("DETERMINISM rest-pose spread across %d runs: %.3f cm" % (len(rest), max(math.dist(a, b) for a in rest for b in rest)))

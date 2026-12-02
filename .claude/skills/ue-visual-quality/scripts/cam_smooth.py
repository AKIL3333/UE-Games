#!/usr/bin/env python3
"""How smooth the rendered lens is, from a per-frame camera log: the lens position's second difference (a jolt) and the
view direction's angular acceleration, with each cut and the two frames after it left out.

    python3 cam_smooth.py <log.txt> [--tag CAM] [--top 12] [--bar-pos 2.0] [--bar-rot 0.25]

The game writes one line per rendered frame (behind a flag such as -camlog), after the camera step, from the camera actually
rendered (not an internal boom a cinematic may be overriding):

    CAM <x> <y> <z> ry=<yaw deg> rp=<pitch deg> fov=<deg> cut=<0|1> ph=<phase> shot=<shot index> t=<seconds>

x y z in Unreal units (cm); ph, shot and t are optional labels; cut=1 on the frame a shot changes. Other text on the line is
ignored, so the tag can sit inside a normal log line. Prints the worst frames and how many frames are over the bars:
--bar-pos (cm per frame squared, default 2: a visible jolt at 30 fps) and --bar-rot (degrees per frame squared, default 0.25).
Look for alternating signs in the worst stretch: that is a lens reacting to an answer that flips frame to frame.
"""
import argparse, math, re


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log"); ap.add_argument("--tag", default="CAM"); ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--bar-pos", type=float, default=2.0); ap.add_argument("--bar-rot", type=float, default=0.25)
    a = ap.parse_args()
    pat = re.compile(r"\b" + re.escape(a.tag) + r"\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)(.*)")
    rows = []
    for ln in open(a.log, errors="ignore"):
        m = pat.search(ln)
        if not m: continue
        kv = dict(re.findall(r"(\w+)=(-?[\w.]+)", m.group(4)))
        try:
            rows.append(dict(p=tuple(float(m.group(i)) for i in (1, 2, 3)), ry=float(kv["ry"]), rp=float(kv["rp"]),
                             fov=float(kv.get("fov", 0)), cut=int(float(kv.get("cut", 0))), ph=kv.get("ph", "-"), shot=kv.get("shot", "-")))
        except (KeyError, ValueError):
            pass
    if len(rows) < 3: raise SystemExit(f"fewer than 3 '{a.tag}' lines with ry= and rp= in {a.log}")

    def fwd(r):
        y, p = math.radians(r["ry"]), math.radians(r["rp"]); return (math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p))

    def ang(u, v): return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(u, v))))))

    out = []; skip = 0
    for i in range(2, len(rows)):
        if rows[i]["cut"]: skip = 3
        if skip > 0: skip -= 1; continue
        A, B, C = rows[i - 2], rows[i - 1], rows[i]
        d2 = math.dist([C["p"][k] - 2 * B["p"][k] + A["p"][k] for k in range(3)], [0, 0, 0])
        turn = ang(fwd(B), fwd(C))
        dy1 = (B["ry"] - A["ry"] + 180) % 360 - 180; dy2 = (C["ry"] - B["ry"] + 180) % 360 - 180
        aa = math.hypot(dy2 - dy1, (C["rp"] - B["rp"]) - (B["rp"] - A["rp"]))
        out.append((i, C["ph"], C["shot"], d2, turn, aa, abs(C["fov"] - B["fov"])))
    print("frames", len(rows), "measured", len(out))
    for name, k, bar in (("position jolt (units/frame^2)", 3, a.bar_pos), ("rotation jolt (deg/frame^2)", 5, a.bar_rot)):
        over = [o for o in out if o[k] > bar]; ph = {}
        for o in over: ph[o[1]] = ph.get(o[1], 0) + 1
        print(f"{name}: worst {max(o[k] for o in out):.2f}, frames over {bar}: {len(over)} by phase {ph}")
        for o in sorted(out, key=lambda o: -o[k])[:a.top]:
            print(f"   frame {o[0]:5d} ph {o[1]:>7} shot {o[2]:>3}  d2 {o[3]:6.2f}  turn {o[4]:5.2f} deg/f  rot-jolt {o[5]:5.2f}  dfov {o[6]:.2f}")
    print(f"CAM_SMOOTH pos_over={sum(o[3] > a.bar_pos for o in out)} rot_over={sum(o[5] > a.bar_rot for o in out)} "
          f"worst_pos={max(o[3] for o in out):.2f} worst_rot={max(o[5] for o in out):.2f}")


if __name__ == "__main__":
    main()

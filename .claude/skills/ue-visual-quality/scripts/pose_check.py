#!/usr/bin/env python3
"""How the drawn bodies move, from a per-frame bone log: twitches, snaps and sliding feet.

    python3 pose_check.py <log.txt> [--tag POSE] [--who hero] [--root Pelvis] [--world Foot,Calf] [--feet L_Foot,R_Foot]

The game writes one line per drawn frame and character (behind a flag such as -poselog), from the pose actually drawn:

    POSE f=<frame> who=<name> ph=<phase> act=<action> Pelvis=x,y,z Head=x,y,z L_Hand=x,y,z R_Hand=x,y,z L_Foot=x,y,z ...

positions in world Unreal units (cm). Measures, for every bone listed:
  zigzag  a bone that goes out and comes straight back between consecutive frames (over 2.5 cm each way): a twitch.
          Bones whose names contain a --world word (feet, calves) are measured in the world, where a planted foot must not
          move; the rest relative to --root (the pose itself).
  pop     a second difference in the world over 12 cm (30 cm for names containing "Hand"): a snap.
  skate   a --feet bone within 3 cm of the run's floor height that slides more than 0.6 cm in a frame.
Gaps in the frame numbers and phase changes (cuts) are skipped. A fast swing turns sharply and is right: a pop leaves
stillness and comes straight back. Prove the measures fire on the old code before trusting a zero.
"""
import argparse, collections, math, re


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log"); ap.add_argument("--tag", default="POSE"); ap.add_argument("--who", default=None)
    ap.add_argument("--root", default="Pelvis"); ap.add_argument("--world", default="Foot,Calf"); ap.add_argument("--feet", default="L_Foot,R_Foot")
    a = ap.parse_args()
    world = [w for w in a.world.split(",") if w]; feet = [f for f in a.feet.split(",") if f]
    rows = []
    for line in open(a.log, errors="ignore"):
        if a.tag not in line or (a.who and f"who={a.who}" not in line): continue
        m = re.search(r"f=(\d+).*?ph=(\w+).*?act=(\w+)(.*)", line)
        if not m: continue
        bones = {k: tuple(map(float, v.split(","))) for k, v in re.findall(r"(\w+)=(-?[\d.]+,-?[\d.]+,-?[\d.]+)", m.group(4))}
        if a.root in bones: rows.append((int(m.group(1)), m.group(2), m.group(3), bones))
    if len(rows) < 3: raise SystemExit(f"fewer than 3 '{a.tag}' lines" + (f" for who={a.who}" if a.who else "") + f" with {a.root}=x,y,z")

    def sub(p, q): return (p[0] - q[0], p[1] - q[1], p[2] - q[2])
    def ln(p): return math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
    def dot(p, q): return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]

    names = [b for b in rows[0][3] if b != a.root]; f0 = rows[0][0]
    zig = collections.Counter(); zigw = []; pops = []; skate = []
    fz = [r[3][f][2] for r in rows for f in feet if f in r[3]]; floor = min(fz) if fz else None
    for i in range(1, len(rows) - 1):
        A, B, C = rows[i - 1], rows[i], rows[i + 1]
        if B[0] - A[0] != 1 or C[0] - B[0] != 1 or A[1] != B[1] or B[1] != C[1]: continue
        for n in names:
            if n not in A[3] or n not in B[3] or n not in C[3]: continue
            if any(w in n for w in world): ra, rb, rc = A[3][n], B[3][n], C[3][n]
            else: ra, rb, rc = sub(A[3][n], A[3][a.root]), sub(B[3][n], B[3][a.root]), sub(C[3][n], C[3][a.root])
            d1, d2 = sub(rb, ra), sub(rc, rb); l1, l2 = ln(d1), ln(d2)
            if l1 > 2.5 and l2 > 2.5 and dot(d1, d2) < -0.6 * l1 * l2: zig[n] += 1; zigw.append((round(min(l1, l2), 1), B[0] - f0, n, B[2]))
            dd = ln(sub(sub(C[3][n], B[3][n]), sub(B[3][n], A[3][n])))
            if dd > (30.0 if "Hand" in n else 12.0): pops.append((round(dd, 1), B[0] - f0, n, B[2]))
        if floor is None: continue
        for n in feet:
            if n in A[3] and n in B[3] and A[3][n][2] < floor + 3.0 and B[3][n][2] < floor + 3.0:
                h = math.hypot(B[3][n][0] - A[3][n][0], B[3][n][1] - A[3][n][1])
                if h > 0.6: skate.append((round(h, 1), B[0] - f0, n, B[2]))
    print(f"{a.who or 'all'}: frames {len(rows)}" + (f"  floor z {floor:.1f}" if floor is not None else ""))
    print(f"zigzag (>2.5 out and back): {sum(zig.values())}  by bone {dict(zig)}\n  worst (size, frame, bone, action): {sorted(zigw, reverse=True)[:8]}")
    print(f"pop (2nd difference over 12, hands 30): {len(pops)}  worst: {sorted(pops, reverse=True)[:8]}")
    print(f"skate (planted foot sliding > 0.6/frame): {len(skate)} frames, {sum(s[0] for s in skate):.0f} in all  worst: {sorted(skate, reverse=True)[:8]}")
    print(f"POSE_CHECK zigzag={sum(zig.values())} pop={len(pops)} skate={len(skate)}")


if __name__ == "__main__":
    main()

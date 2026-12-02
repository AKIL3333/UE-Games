#!/usr/bin/env python3
"""motion_checks.py: per-frame checks of how characters and animals move, from the pose log the game writes.

  python motion_checks.py <pose.csv> [--feet foot_l,foot_r] [--trunk pelvis,head] [--actor NAME] [--strict]
  python motion_checks.py --selftest

The log: one row per actor per frame, centimetres, degrees and seconds (UE axes: Z up, yaw about Z, 0 = +X):
  frame,t,actor,yaw,root_x,root_y,root_z,<point>_x,<point>_y,<point>_z,...
  - yaw:        the DRAWN facing (the mesh's yaw as shown), not the capsule's or the input's.
  - root_*:     the body's position (capsule or body centre).
  - points:     feet or paws, pelvis, head, chest... any bone, in world space, read after the final pose of that frame.
  - optional <foot>_gz:      the ground height under that foot (from the height grid or a trace).
  - optional <foot>_sole:    how far that foot's logged point sits above the sole when the foot stands flat (cm). A foot
                             BONE is 10-17 cm above the sole on most rigs: without this, or --sole, a bone reads as
                             floating on every planted frame. PoseLog.h (beside this script) writes it from the rest pose.
  - optional <foot>_planted: 1 while the game's foot lock holds that foot down, else 0. Log it: a guess from heights is weaker.

What it measures, per actor:
  slide       planted feet's horizontal speed, mean and 95th percentile (cm/s); `sliding` = planted frames over --slide-max
  float/sink  planted feet more than --float cm above or --sink cm below the ground (needs <foot>_gz); heights are measured
              from the sole: <foot>_sole, else --sole CM, else --sole auto (each foot's 10th-percentile height over the
              ground: it trusts that the feet are planted right most of the time), else 0 (the logged point IS the sole)
  shake       second difference of each trunk point in the body's own frame (cm): mean, 95th, max; `zigzag` = frames whose
              second difference flips sign on an axis with both sides over --zig cm (a jitter, not a move)
  yaw_steps   frames whose drawn yaw changes by more than --yaw-step degrees
  crab        moving frames (over --crab-speed cm/s) whose travel leads the drawn facing by more than --crab-deg degrees
              (an animal or a walker sliding sideways); `crab_worst` is the largest angle
It informs: read the numbers against the clip and the stills. --strict exits 1 when float, sink, yaw_steps or crab are not 0.
Prove a new check on the old behaviour first (a switch that brings the fault back), then trust its zero.
Standard library only.
"""
import argparse, csv, math, sys


def pct(v, q):
    if not v:
        return 0.0
    s = sorted(v)
    return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def load(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit("NO ROWS in %s" % path)
    need = {"frame", "t", "actor", "yaw", "root_x", "root_y", "root_z"}
    miss = need - set(rows[0])
    if miss:
        sys.exit("MISSING columns %s (see the header of this script)" % ", ".join(sorted(miss)))
    return rows


def points(cols):
    return sorted({c[:-2] for c in cols if c.endswith("_x") and c[:-2] + "_y" in cols and c[:-2] + "_z" in cols and c != "root_x"})


def analyse(rows, feet, trunk, a):
    rows = sorted(rows, key=lambda r: int(float(r["frame"])))
    F = lambda r, k: float(r[k]) if r.get(k, "") not in ("", None) else None
    n = len(rows)
    out = {"frames": n}
    # feet
    slides, sliding, flt, snk, planted_frames, soles, notes = [], 0, 0, 0, 0, {}, []
    for ft in feet:
        zs = [F(r, ft + "_z") for r in rows]
        measured_z = [z for z in zs if z is not None]
        if not measured_z:
            continue  # mixed-actor logs also contain columns belonging to other actors
        low = pct(measured_z, 0.05)
        has_flag = any(r.get(ft + "_planted", "") not in ("", None) for r in rows)
        has_gz = any(r.get(ft + "_gz", "") not in ("", None) for r in rows)
        has_sole = any(r.get(ft + "_sole", "") not in ("", None) for r in rows)
        # the sole: how far the logged point sits above the sole when standing flat (a foot bone sits 10-17 cm up)
        sole_arg = str(getattr(a, "sole", "") or "")
        if has_sole:
            sole, how = None, "column"
        elif sole_arg == "auto" and has_gz:
            sole = pct([F(r, ft + "_z") - F(r, ft + "_gz") for r in rows
                        if F(r, ft + "_z") is not None and F(r, ft + "_gz") is not None], 0.10)
            how = "auto"
        elif sole_arg not in ("", "auto"):
            sole, how = float(sole_arg), "given"
        else:
            sole, how = 0.0, "none"
        soles[ft] = (sole, how)
        prev = None
        heights = []
        for r in rows:
            x, y, z, t = F(r, ft + "_x"), F(r, ft + "_y"), F(r, ft + "_z"), F(r, "t")
            if z is None:
                prev = None
                continue
            gz = F(r, ft + "_gz") if has_gz else None
            s = (F(r, ft + "_sole") or 0.0) if has_sole else sole
            h = z - gz - s if gz is not None else None       # the sole's height over the ground
            if has_flag:
                pl = F(r, ft + "_planted") is not None and F(r, ft + "_planted") >= 0.5
            elif h is not None:
                pl = h < a.contact
            else:
                pl = z - low < a.contact
            if pl:
                planted_frames += 1
                if h is not None:
                    heights.append(h)
                    if h > a.float:
                        flt += 1
                    if -h > a.sink:
                        snk += 1
                if x is None or y is None:
                    prev = None
                    continue
                if prev is not None and t > prev[2]:
                    v = math.hypot(x - prev[0], y - prev[1]) / (t - prev[2])
                    slides.append(v)
                    if v > a.slide_max:
                        sliding += 1
                prev = (x, y, t)
            else:
                prev = None
        if how == "none" and has_gz:
            hs = heights or [F(r, ft + "_z") - F(r, ft + "_gz") for r in rows
                             if F(r, ft + "_z") is not None and F(r, ft + "_gz") is not None]
            m = pct(hs, 0.5) if hs else 0.0
            if m > a.float:
                notes.append("%s's logged point sits %.1f cm over the ground at the median%s: if it is the foot bone, not the "
                             "sole, log %s_sole or pass --sole auto (or the bone's height in cm) before reading float"
                             % (ft, m, " of planted frames" if heights else "", ft))
    out.update(soles=soles, notes=notes)
    out.update(planted=planted_frames, slide_mean=sum(slides) / len(slides) if slides else 0.0, slide_p95=pct(slides, 0.95),
               sliding=sliding, float=flt, sink=snk)
    # trunk shake, in the body's own frame
    d2s, zig = [], 0
    for p in trunk:
        prev2 = prev1 = prev_d2 = None
        for r in rows:
            x, y, z = (F(r, p + axis) for axis in ("_x", "_y", "_z"))
            if x is None or y is None or z is None:
                prev2 = prev1 = prev_d2 = None
                continue
            yaw = math.radians(F(r, "yaw"))
            dx, dy, dz = x - F(r, "root_x"), y - F(r, "root_y"), z - F(r, "root_z")
            c, s = math.cos(-yaw), math.sin(-yaw)
            pos = (c * dx - s * dy, s * dx + c * dy, dz)
            if prev2 is not None:
                d2 = tuple(pos[k] - 2 * prev1[k] + prev2[k] for k in range(3))
                d2s.append(math.sqrt(sum(v * v for v in d2)))
                if prev_d2 is not None and any(u * v < 0 and min(abs(u), abs(v)) > a.zig for u, v in zip(prev_d2, d2)):
                    zig += 1
                prev_d2 = d2
            prev2, prev1 = prev1, pos
    out.update(shake_mean=sum(d2s) / len(d2s) if d2s else 0.0, shake_p95=pct(d2s, 0.95), shake_max=max(d2s) if d2s else 0.0, zigzag=zig)
    # yaw steps and crab
    ysteps, crab, worst = 0, 0, 0.0
    for i in range(1, n):
        r0, r1 = rows[i - 1], rows[i]
        if abs(wrap(F(r1, "yaw") - F(r0, "yaw"))) > a.yaw_step:
            ysteps += 1
        dt = F(r1, "t") - F(r0, "t")
        if dt <= 0:
            continue
        vx, vy = (F(r1, "root_x") - F(r0, "root_x")) / dt, (F(r1, "root_y") - F(r0, "root_y")) / dt
        if math.hypot(vx, vy) > a.crab_speed:
            off = abs(wrap(math.degrees(math.atan2(vy, vx)) - F(r1, "yaw")))
            if off > a.crab_deg:
                crab += 1
                worst = max(worst, off)
    out.update(yaw_steps=ysteps, crab=crab, crab_worst=worst)
    return out


def run(path, a):
    rows = load(path)
    pts = points(rows[0].keys())
    feet = a.feet.split(",") if a.feet else [p for p in pts if any(k in p.lower() for k in ("foot", "paw", "ankle", "toe"))]
    trunk = a.trunk.split(",") if a.trunk else [p for p in pts if any(k in p.lower() for k in ("pelvis", "head", "chest"))]
    for p in feet + trunk:
        if p not in pts:
            sys.exit("NO POINT %s in the log (points: %s)" % (p, ", ".join(pts)))
    by = {}
    for r in rows:
        if not a.actor or r["actor"] == a.actor:
            by.setdefault(r["actor"], []).append(r)
    tot = {"sliding": 0, "float": 0, "sink": 0, "zigzag": 0, "yaw_steps": 0, "crab": 0}
    worst_slide = 0.0
    for name, rs in sorted(by.items()):
        o = analyse(rs, feet, trunk, a)
        print("MOTION actor=%s frames=%d planted=%d slide_mean=%.1f slide_p95=%.1f sliding=%d float=%d sink=%d shake_mean=%.2f "
              "shake_p95=%.2f shake_max=%.1f zigzag=%d yaw_steps=%d crab=%d crab_worst=%.0f"
              % (name, o["frames"], o["planted"], o["slide_mean"], o["slide_p95"], o["sliding"], o["float"], o["sink"],
                 o["shake_mean"], o["shake_p95"], o["shake_max"], o["zigzag"], o["yaw_steps"], o["crab"], o["crab_worst"]))
        for ft, (s, how) in o["soles"].items():
            if how in ("auto", "given"):
                print("MOTION_SOLE actor=%s %s=%.1f cm (%s)" % (name, ft, s, how))
        for line in o["notes"]:
            print("MOTION_NOTE actor=%s %s" % (name, line))
        for k in tot:
            tot[k] += o[k]
        worst_slide = max(worst_slide, o["slide_mean"])
    print("MOTION_RESULT actors=%d feet=%s trunk=%s worst_slide_mean=%.1f %s"
          % (len(by), ",".join(feet) or "-", ",".join(trunk) or "-", worst_slide, " ".join("%s=%d" % kv for kv in tot.items())))
    if a.strict and (tot["float"] or tot["sink"] or tot["yaw_steps"] or tot["crab"]):
        return 1
    return 0


def selftest(a):
    """A synthetic walker: clean, then one fault at a time. Each check must stay quiet on clean motion and fire on its fault."""
    import contextlib, io, os, tempfile

    def walk(fault, bone=0.0, sole_col=False):
        rows, fps, speed, stride = [], 30.0, 120.0, 60.0
        lock = {"foot_l": None, "foot_r": None}
        for i in range(240):
            t = i / fps
            x = speed * t
            yaw = 0.0
            ry = 0.0
            if fault == "crab":
                ry = 0.8 * speed * t            # moving 39 degrees off the facing
            if fault == "yaw" and i == 120:
                yaw = 30.0
            r = {"frame": i, "t": "%.5f" % t, "actor": "walker", "yaw": yaw, "root_x": x, "root_y": ry, "root_z": 90.0}
            for side, sgn, ph in (("foot_l", 1, 0.0), ("foot_r", -1, 0.5)):
                cyc = (x / (2 * stride) + ph) % 1.0
                planted = cyc < 0.5
                if planted:
                    if lock[side] is None:
                        lock[side] = x + stride / 2
                    fx = lock[side]
                    if fault == "slide":
                        fx += 40.0 * (cyc * 2 * stride / speed)   # the planted foot skates at 40 cm/s
                    fz = 0.0
                else:
                    lock[side] = None
                    fx = x + stride / 2 - stride + (cyc - 0.5) * 2 * 2 * stride
                    fz = 8.0 * math.sin((cyc - 0.5) * 2 * math.pi)
                if fault in ("float", "late-float") and planted and 100 <= i < 110:
                    fz = 8.0
                r.update({side + "_x": fx, side + "_y": ry + sgn * 12.0, side + "_z": fz + bone, side + "_gz": 0.0})
                if fault != "noflag":
                    r[side + "_planted"] = int(planted)
                if sole_col:
                    r[side + "_sole"] = bone
            jit = (2.0 if i % 2 else -2.0) if fault == "shake" and 60 <= i < 120 else 0.0
            r.update(pelvis_x=x, pelvis_y=ry + jit, pelvis_z=95.0 + 2.0 * math.sin(4 * math.pi * x / (2 * stride)),
                     head_x=x + 5, head_y=ry, head_z=165.0)
            if fault == "late-float" and i == 0:
                for col in r:
                    if col.startswith(("foot_", "pelvis_", "head_")):
                        r[col] = ""
            rows.append(r)
        fd, p = tempfile.mkstemp(suffix=".csv")
        with os.fdopen(fd, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        return p

    def one(fault, bone=0.0, sole_col=False, sole=""):
        p = walk(fault, bone, sole_col)
        rows = load(p)
        os.remove(p)
        b = argparse.Namespace(**vars(a)); b.sole = sole
        return analyse(rows, ["foot_l", "foot_r"], ["pelvis", "head"], b)

    clean = one("clean")
    # Exercise actor-level point discovery through the same entry point as --strict.
    late_path = walk("late-float", bone=16.0, sole_col=True)
    opts = argparse.Namespace(**vars(a))
    opts.actor, opts.feet, opts.trunk, opts.strict = "", "", "", True
    try:
        with contextlib.redirect_stdout(io.StringIO()) as log:
            late_result = run(late_path, opts)
    finally:
        os.remove(late_path)
    checks = [
        ("clean is quiet", clean["sliding"] == 0 and clean["float"] == 0 and clean["sink"] == 0 and clean["zigzag"] == 0
         and clean["yaw_steps"] == 0 and clean["crab"] == 0 and clean["slide_mean"] < 1.0),
        ("slide fires", one("slide")["sliding"] > 50),
        ("float fires", one("float")["float"] > 0),
        ("shake fires", one("shake")["zigzag"] > 30),
        ("yaw step fires", one("yaw")["yaw_steps"] == 2),
        ("crab fires", one("crab")["crab"] > 200),
        # a foot BONE 16 cm over the sole: misread without the sole (and a note says so), quiet with it, a real float still fires
        ("bone, no sole", one("clean", 16.0)["float"] > 100 and len(one("clean", 16.0)["notes"]) == 2),
        ("sole column", one("clean", 16.0, sole_col=True)["float"] == 0 and one("float", 16.0, sole_col=True)["float"] > 0),
        ("late pose data", late_result == 1 and " float=10 " in log.getvalue()),
        ("sole auto", one("clean", 16.0, sole="auto")["float"] == 0 and one("float", 16.0, sole="auto")["float"] > 0),
        ("sole given", one("clean", 16.0, sole="16")["float"] == 0),
        ("no flag + sole", one("noflag", 16.0, sole_col=True)["planted"] > 0.9 * clean["planted"]),
        ("clean: no note", not clean["notes"]),
    ]
    for name, ok in checks:
        print("SELFTEST %-15s %s" % (name, "ok" if ok else "FAIL"))
    print("SELFTEST %s" % ("PASS" if all(ok for _, ok in checks) else "FAIL"))
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", nargs="?")
    ap.add_argument("--feet", default="")
    ap.add_argument("--trunk", default="")
    ap.add_argument("--actor", default="")
    ap.add_argument("--contact", type=float, default=3.0, help="cm above the ground that still counts as planted (no _planted column)")
    ap.add_argument("--slide-max", type=float, default=30.0, help="cm/s: a planted foot faster than this is sliding")
    ap.add_argument("--float", type=float, default=5.0, help="cm above the ground: a planted foot floating")
    ap.add_argument("--sink", type=float, default=3.0, help="cm below the ground: a planted foot sinking")
    ap.add_argument("--sole", default="", help="cm from the logged foot point down to the sole (a foot bone: 10-17), or 'auto' "
                                                "(each foot's 10th-percentile height over the ground); a <foot>_sole column wins")
    ap.add_argument("--zig", type=float, default=0.5, help="cm: a second difference flipping sign above this both sides is a zig-zag")
    ap.add_argument("--yaw-step", type=float, default=15.0)
    ap.add_argument("--crab-speed", type=float, default=50.0)
    ap.add_argument("--crab-deg", type=float, default=30.0)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest(a))
    if not a.log:
        ap.error("give the pose log, or --selftest")
    sys.exit(run(a.log, a))

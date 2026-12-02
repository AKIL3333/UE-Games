#!/usr/bin/env python3
"""Every non-chase cut names its trigger, and the chase camera holds the clip.

    python check_cut_reasons.py <clip prefix|clip.mp4> [--frames N] [--window 6] [--min-chase 0.8] [--json out]
    python check_cut_reasons.py --selftest

Reads <prefix>_director.csv (event,<f>,<name> / cut,<f>,<shot_id>; cut,<f>,chase returns to chase).
PASS when every cut to a shot other than chase has an event at frames [cut-6, cut] (same frame counts), and the frames
on shot 'chase' (frames before the first cut count as chase) are >= 80 % of the clip. Clip length: --frames, else the
track.csv rows, else the mp4 frame count. JSON: <prefix>_cut_reasons.json by default.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C


def analyse(events, cuts, n, window=6, min_chase=0.8):
    rows, bad = [], []
    for f, shot in cuts:
        if shot == "chase": continue
        why = [e for e in events if f - window <= e[0] <= f]
        rows.append({"frame": f, "shot": shot, "trigger": why[-1][1] if why else None, "trigger_frame": why[-1][0] if why else None})
        if not why: bad.append(f"{shot}@{f}")
    shots = C.shot_per_frame(cuts, n)
    chase = sum(1 for s in shots if s == "chase") / max(n, 1)
    lens = {}
    for s, a, b in C.shot_ranges(cuts, n): lens.setdefault(s, []).append(round((b - a + 1) / C.FPS, 2))
    fails = []
    if bad: fails.append(f"untriggered={','.join(bad)}")
    if chase < min_chase: fails.append(f"chase={chase:.1%}<{min_chase:.0%}")
    if n <= 0: fails.append("no_frames")
    return not fails, fails, {"frames": n, "chase_share": round(chase, 4), "cuts": rows, "shot_lengths_s": lens}


def selftest():
    ev = [(0, "stage_start"), (300, "countdown_end"), (1200, "jump")]
    good = [(0, "orbit"), (120, "chase"), (303, "rack"), (420, "chase"), (1206, "lowcam"), (1300, "chase")]
    ok, f, d = analyse(ev, good, 2400); assert ok, (f, d)
    ok, f, _ = analyse(ev, good[:4] + [(1207, "lowcam"), (1300, "chase")], 2400)  # 7 frames after the event: too late
    assert not ok and "lowcam@1207" in f[0], f
    ok, f, _ = analyse(ev, [(0, "orbit"), (600, "chase")], 2400)  # 25 % off chase
    assert not ok and f[0].startswith("chase="), f
    ok, f, _ = analyse(ev, [(299, "rack"), (400, "chase")], 2400)  # cut before its event
    assert not ok, f
    print("check_cut_reasons PASS selftest (clean passes; late cut, early cut and chase 75 % caught)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--frames", type=int); ap.add_argument("--window", type=int, default=6)
    ap.add_argument("--min-chase", type=float, default=0.8); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip)
    if not os.path.exists(p + "_director.csv"): return C.result("CUT_REASONS", False, "no director csv", {}, None)
    ev, cuts = C.read_director(p)
    n = a.frames
    if not n:
        tr = C.read_track(p); n = len(next(iter(tr.values()))) if tr else (C.video_len(p) if os.path.exists(p + ".mp4") else 0)
    ok, fails, d = analyse(ev, cuts, n, a.window, a.min_chase)
    for c in d["cuts"]: print(f"CUT {c['frame']:6d} -> {c['shot']:<14} trigger={c['trigger']}@{c['trigger_frame']}")
    s = f"chase={d['chase_share']:.1%} cuts={len(d['cuts'])} " + (" ".join(fails) if fails else "all triggered")
    return C.result("CUT_REASONS", ok, s, d, a.json or p + "_cut_reasons.json")


if __name__ == "__main__":
    sys.exit(main())

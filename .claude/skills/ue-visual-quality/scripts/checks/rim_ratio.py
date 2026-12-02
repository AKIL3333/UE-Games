#!/usr/bin/env python3
"""Backlit shots: is the subject's silhouette edge clearly brighter than its shadow side (rim : fill)?

    python rim_ratio.py <clip prefix|clip.mp4|frames dir> --frames a-b [--frames c-d ...]
        [--box track|x,y,w,h] [--rim-fill-min R] [--step K] [--json out]
    python rim_ratio.py --selftest

--box track (default): the car box per frame from <prefix>_track.csv (car_x0..car_y1, as focus_check.py); frames with
no box are skipped. --box x,y,w,h: a fixed box in video pixels (needed for a frames dir, which has no track).
Per sampled frame (every --step'th, default ~24 per window), inside the box, in LINEAR light (sRGB decoded, Rec.709
luminance):
- rim  = mean of the brightest 5 % of the edge band: Canny edges of the box (the silhouette and panel lines) grown by
  2 px; under 50 edge pixels -> the box border band (4 % of the short side) instead.
- fill = median of the box interior (the box shrunk by 20 % per side): on a backlit subject, the shadow side.
ratio = rim / fill (fill floored at 1e-4), stops = log2(ratio); the window value is the median over its frames.
PASS when the window median >= --rim-fill-min (every window); no R given -> N/A (exit 0, values printed).
Limits: the box is a rectangle, not a mask, so a bright sky edge inside the box border reads as rim, and a specular
highlight on a panel line can too; check the stills by eye. JSON: <prefix>_rim_ratio.json (or <dir>/rim_ratio.json).
"""
import argparse, math, os, shutil, sys, tempfile
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C

TOP, GROW, SHRINK, BORDER = 0.05, 2, 0.20, 0.04
LUT = np.array([(c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in range(256)], np.float32)


def rim_fill(im, box):
    """BGR frame, box (x0,y0,x1,y1) -> (rim, fill) linear luminance, or None when the box is too small."""
    h, w = im.shape[:2]
    x0, y0, x1, y1 = max(box[0], 0), max(box[1], 0), min(box[2], w), min(box[3], h)
    if x1 - x0 < 16 or y1 - y0 < 16: return None
    crop = im[y0:y1, x0:x1]
    lin = LUT[crop]; Y = 0.0722 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.2126 * lin[..., 2]
    edge = cv2.dilate(cv2.Canny(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), 40, 120), np.ones((3, 3), np.uint8), iterations=GROW) > 0
    if edge.sum() < 50:
        b = max(2, int(BORDER * min(crop.shape[:2]))); edge = np.ones(Y.shape, bool); edge[b:-b, b:-b] = False
    v = np.sort(Y[edge]); rim = float(v[int(len(v) * (1 - TOP)):].mean())
    H, W = Y.shape; dy, dx = int(H * SHRINK), int(W * SHRINK)
    return rim, float(np.median(Y[dy:H - dy, dx:W - dx]))


def run(a):
    src = a.clip; isdir = os.path.isdir(src)
    out = a.json or (os.path.join(src, "rim_ratio.json") if isdir else C.prefix(src) + "_rim_ratio.json")
    if a.box == "track":
        if isdir: return C.result("RIM_RATIO", False, "a frames dir needs --box x,y,w,h", {}, None)
        tr = C.read_track(C.prefix(src))
        if "x0" not in tr: return C.result("RIM_RATIO", False, "no car box columns in track.csv; pass --box x,y,w,h", {}, None)
        boxf = lambda f: C.car_box(tr, f)
    else:
        x, y, w, h = (int(float(v)) for v in a.box.split(",")); boxf = lambda f: (x, y, x + w, y + h)
    wins, lines, any_fail = [], [], False
    for wnd in a.frames:
        f0, f1 = C.frame_range(wnd); step = a.step or max(1, (f1 - f0 + 1) // 24); per = []
        for i, im in C.frames_any(src, f0, f1, step):
            b = boxf(i); r = rim_fill(im, b) if b else None
            if r: per.append((i, r[0], r[1], r[0] / max(r[1], 1e-4)))
        if not per:
            wins.append({"frames": wnd, "status": "N/A", "note": "no box"}); lines.append(f"{wnd}: no box"); continue
        ratio = float(np.median([p[3] for p in per])); stops = math.log2(ratio)
        st = "N/A" if a.rim_fill_min is None else "PASS" if ratio >= a.rim_fill_min else "FAIL"; any_fail |= st == "FAIL"
        wins.append({"frames": wnd, "status": st, "ratio": ratio, "stops": stops, "n_frames": len(per),
                     "per_frame": [{"frame": p[0], "rim": p[1], "fill": p[2], "ratio": p[3]} for p in per]})
        lines.append(f"{wnd}: rim:fill {ratio:.2f} ({stops:+.1f} stops)" + (f" min {a.rim_fill_min}" if a.rim_fill_min else "") + f" {st}")
    na = a.rim_fill_min is None or all(w["status"] == "N/A" for w in wins)
    return C.result("RIM_RATIO", not any_fail, "; ".join(lines), {"box": a.box, "linear": True, "windows": wins}, out, na=na)


def selftest():
    rng = np.random.default_rng(2); H, W = 540, 960
    def scene(body, bg, rim):  # car-like ellipse in the box (300,200)-(660,440); rim: 3 px bright outline on its top half
        im = np.full((H, W, 3), bg, np.uint8)
        cv2.ellipse(im, (480, 330), (160, 90), 0, 0, 360, (body,) * 3, -1)
        if rim: cv2.ellipse(im, (480, 330), (160, 90), 0, 180, 360, (rim,) * 3, 3)
        return np.clip(im.astype(int) + rng.integers(-5, 6, im.shape), 0, 255).astype(np.uint8)
    box = (300, 200, 660, 440)
    flat, lit = scene(150, 120, 0), scene(45, 70, 235)
    rf = rim_fill(flat, box); rl = rim_fill(lit, box)
    assert rf[0] / rf[1] < 2.0, rf
    assert rl[0] / rl[1] > 4.0, rl
    d = tempfile.mkdtemp()
    try:  # end to end: frames dir with a fixed box, and an mp4 + track.csv with --box track
        for i in range(6): cv2.imwrite(os.path.join(d, f"f_{i:06d}.png"), flat if i < 3 else lit)
        j = ["--json", os.path.join(d, "o.json")]
        assert main([d, "--frames", "3-5", "--box", "300,200,360,240", "--rim-fill-min", "2"] + j) == 0
        assert main([d, "--frames", "0-2", "--box", "300,200,360,240", "--rim-fill-min", "2"] + j) == 1
        p = os.path.join(d, "clip9"); vw = cv2.VideoWriter(p + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), 60, (W, H))
        for i in range(6): vw.write(flat if i < 3 else lit)
        vw.release()
        with open(p + "_track.csv", "w") as fh:
            fh.write("frame,car_x0,car_y0,car_x1,car_y1\n" + "".join(f"{i},300,200,660,440\n" for i in range(6)))
        if os.path.getsize(p + ".mp4") > 1000:  # shortcut: skipped when this OpenCV build has no mp4v encoder
            assert main([p, "--frames", "3-5", "--rim-fill-min", "2"] + j) == 0
            assert main([p, "--frames", "0-2", "--rim-fill-min", "2"] + j) == 1
        assert main([d, "--frames", "0-5", "--box", "300,200,360,240"] + j) == 0  # no R: N/A
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"rim_ratio PASS selftest (flat-lit box {rf[0] / rf[1]:.2f} fails, rim-lit box {rl[0] / rl[1]:.1f} passes, track box read, N/A without R)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--frames", action="append", default=[])
    ap.add_argument("--box", default="track"); ap.add_argument("--rim-fill-min", type=float)
    ap.add_argument("--step", type=int, default=0); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.clip or not a.frames: ap.error("clip and --frames a-b are required")
    return run(a)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Finds local flicker in a filmed run, even while the camera moves.

    python flicker_scan.py <frames_dir> [first] [last] [--maps <out_dir>] [--json <out.json>]
        [--roi x0,y0,x1,y1] [--mask x0,y0,x1,y1 ...] [--mask-file F] [--block N] [--thin K] [--quiet]
    python flicker_scan.py --selftest

Run it on EVERY frame, one process, at low priority (nice -n 19; it uses 6 OpenCV threads, set below).

For every frame t it measures the motion to t-1 and to t+1 (OpenCV DIS optical flow, at 1280x720 whatever the source size),
warps both neighbours onto t and keeps what is left where t is brighter than BOTH warped neighbours, or darker than both.
Real motion warps away; flicker does not, because it is a change of brightness that goes and comes back. A pixel that is
better explained by not moving at all (the HUD) uses the unwarped neighbour instead; occlusions leave a one-sided residual
and are ignored; a sub-pixel flow error at an edge is discounted by the local gradient.

Per window of 15 frames: the worst 32x32 block (mean residual in 0-255 levels), how many frames of the window it fired in
(block > 2), and the frame of the window where it peaked. --roi limits and --mask removes rectangles (pixels of the SOURCE
frame); --mask-file F reads a JSON list of [x0, y0, x1, y1] rectangles, the same as several --mask.
Rule of thumb: a block under 1.5 is clean, 1.5-3 is visible on a big screen if it persists, over 3 is a defect;
`fired` says whether it persists (a one-frame pop is a glitch, a steady 15/15 a shimmer). The JSON and the WORST line give
boxes in source pixels.

--thin K (v2): before the blocks are averaged, residual shapes thinner than K px (at 1280x720) are removed
by a morphological opening of the residual's support. Rain streaks and the edges of window grids sliding past a moving
lens leave 1-2 px lines that the flow cannot follow (v1 worst 3-5 on every rain or facade clip in testing, all
judged motion by eye); flicker of a lamp, a surface or z-fighting is an area and stays. SUMMARY then also prints
worst_raw (without the opening): worst_raw > 3 with worst < 1.5 means thin lines only - look at the map before calling
it rain or edges (thin-geometry shimmer is thin too). run_all.sh passes --thin 5 (that test's rain streaks were 3-5 px wide at 1280x720: --thin 3 left worst 4.5, --thin 5 1.8).
"""
import glob
import json
import os
import sys
import time

import cv2
import numpy as np
cv2.setNumThreads(6)      # one flicker scan at a time on a shared machine, 6 threads, at nice -n 19

BLOCK = 32
THIN = 0
WIN = 15
AW, AH = 1280, 720
SRC = [AW, AH]


def load(path):
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    SRC[0], SRC[1] = bgr.shape[1], bgr.shape[0]
    if bgr.shape[1] != AW: bgr = cv2.resize(bgr, (AW, AH), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return bgr, gray


DIS = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
GX, GY = np.meshgrid(np.arange(AW, dtype=np.float32), np.arange(AH, dtype=np.float32))


def warp_to(c, other):
    """other warped onto c's pixels"""
    f = DIS.calc(c, other, None)
    return cv2.remap(other, GX + f[..., 0], GY + f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)


def residual(c, other):
    w = c - warp_to(c.astype(np.uint8), other.astype(np.uint8))
    z = c - other
    return np.where(np.abs(z) < np.abs(w), z, w)


def blocks(img):
    h, w = img.shape
    return img[:h // BLOCK * BLOCK, :w // BLOCK * BLOCK].reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK).mean((1, 3))


def main(argv=None):
    global BLOCK, THIN
    args = list(sys.argv[1:] if argv is None else argv); maps = None; roi = None; out = None; masks = []; quiet = "--quiet" in args
    if "--selftest" in args: return selftest()
    THIN = 0
    if "--thin" in args: i = args.index("--thin"); THIN = int(args[i + 1]); del args[i:i + 2]
    if "--block" in args: i = args.index("--block"); BLOCK = int(args[i + 1]); del args[i:i + 2]   # 8 px catches 1 px edges that 32 px averages away
    if quiet: args.remove("--quiet")
    if "--maps" in args: i = args.index("--maps"); maps = args[i + 1]; del args[i:i + 2]
    if "--json" in args: i = args.index("--json"); out = args[i + 1]; del args[i:i + 2]
    if "--roi" in args: i = args.index("--roi"); roi = [int(v) for v in args[i + 1].split(",")]; del args[i:i + 2]
    if "--mask-file" in args: i = args.index("--mask-file"); masks += [[int(v) for v in r] for r in json.load(open(args[i + 1]))]; del args[i:i + 2]
    while "--mask" in args: i = args.index("--mask"); masks.append([int(v) for v in args[i + 1].split(",")]); del args[i:i + 2]
    d = args[0]
    fs = sorted(glob.glob(os.path.join(d, "f_*.png")) + glob.glob(os.path.join(d, "f_*.jpg")))
    first = max(1, int(args[1]) if len(args) > 1 else 1); last = min(len(fs) - 2, int(args[2]) if len(args) > 2 else len(fs) - 2)
    if maps: os.makedirs(maps, exist_ok=True)
    cache = {}

    def get(i):
        if i not in cache:
            cache[i] = load(fs[i])
            for k in [k for k in cache if k < i - 2]: del cache[k]
        return cache[i]

    mask = None
    rows = []; t0 = time.time()
    heat = None; hits = None; n = 0; start = first; stack = []; heat_raw = None
    for t in range(first, last + 1):
        _, p = get(t - 1); _, c = get(t); _, nx = get(t + 1)
        cf = c.astype(np.float32)
        r1 = residual(cf, p.astype(np.float32)); r2 = residual(cf, nx.astype(np.float32))
        fl = np.where(np.sign(r1) == np.sign(r2), np.minimum(np.abs(r1), np.abs(r2)), 0.0)
        g = cv2.GaussianBlur(np.hypot(cv2.Sobel(cf, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(cf, cv2.CV_32F, 0, 1, ksize=3)) / 8.0, (5, 5), 0)
        fl = np.maximum(fl - 0.35 * g, 0.0)
        fl[fl < 4.0] = 0.0
        if mask is None:
            kx, ky = AW / SRC[0], AH / SRC[1]
            mask = np.zeros_like(fl); mask[8:-8, 8:-8] = 1.0
            if roi: m2 = np.zeros_like(fl); m2[int(roi[1] * ky):int(roi[3] * ky), int(roi[0] * kx):int(roi[2] * kx)] = 1.0; mask *= m2
            for m in masks: mask[int(m[1] * ky):int(m[3] * ky), int(m[0] * kx):int(m[2] * kx)] = 0.0
        fl *= mask
        if heat_raw is None: heat_raw = np.zeros_like(fl)
        heat_raw += fl
        if THIN > 1:
            keep = cv2.morphologyEx((fl > 0).astype(np.uint8), cv2.MORPH_OPEN, np.ones((THIN, THIN), np.uint8))
            fl = fl * keep
        b = blocks(fl)
        if heat is None: heat = np.zeros_like(fl); hits = np.zeros_like(b, dtype=np.int32)
        heat += fl; n += 1; hits += (b > 2.0).astype(np.int32); stack.append(b)
        if n == WIN or t == last:
            mb = blocks(heat / n); by, bx = np.unravel_index(np.argmax(mb), mb.shape)
            peak = start + int(np.argmax([s[by, bx] for s in stack]))
            rows.append([float(mb[by, bx]), start, t, int(bx * BLOCK), int(by * BLOCK), int(hits[by, bx]), n, heat / n, peak,
                         float(heat.mean() / n), int((mb > 1.5).sum()), int((mb > 3).sum()), float(blocks(heat_raw / n).max())])
            kept = [r for r in rows if r[7] is not None]          # heat maps only for the 10 worst so far (memory)
            if len(kept) > 10: min(kept, key=lambda r: r[0])[7] = None
            if not quiet:
                el = time.time() - t0; rate = (t - first + 1) / max(el, 1e-3)
                print(f"WIN {start:5d}-{t:5d} worst={mb[by, bx]:5.2f} at x={bx * BLOCK:4d} y={by * BLOCK:3d} fired={hits[by, bx]:2d}/{n} peak={peak} "
                      f"mean={heat.mean() / n:5.3f} blocks>1.5={int((mb > 1.5).sum()):3d} blocks>3={int((mb > 3).sum()):3d}  [{rate:.1f} f/s, eta {(last - t) / rate / 60:.1f} min]", flush=True)
            heat = None; n = 0; start = t + 1; stack = []; heat_raw = None
    k = SRC[0] / AW
    def sbox(x, y): return [int(x * k), int(y * k), int((x + BLOCK) * k), int((y + BLOCK) * k)]
    allrows = sorted(rows, key=lambda r: -r[0])
    allmean = np.mean([r[9] for r in rows]) if rows else 0
    el = time.time() - t0
    print(f"SUMMARY frames={last - first + 1} windows={len(rows)} worst={allrows[0][0] if rows else 0:.2f} mean={allmean:.3f} "
          f"windows>1.5={sum(r[0] > 1.5 for r in rows)} windows>3={sum(r[0] > 3 for r in rows)} seconds={el:.0f}"
          + (f" thin={THIN} worst_raw={max(r[12] for r in rows):.2f}" if THIN > 1 and rows else ""))
    print("WORST", [(round(r[0], 2), r[1], r[2], *sbox(r[3], r[4]), f"{r[5]}/{r[6]}", r[8]) for r in allrows[:10]])
    mapfiles = {}
    if maps:
        for r in allrows[:10]:
            score, a, b_, x, y, h, nn, hm, peak = r[:9]
            bgr, _ = load(fs[peak])
            kk = np.clip(hm / 4.0, 0, 1)[..., None]
            o = bgr.astype(np.float32) * (1 - .8 * kk) + np.array([20, 30, 255], np.float32) * .8 * kk
            cv2.rectangle(o, (x, y), (x + BLOCK, y + BLOCK), (0, 255, 255), 2)
            fn = os.path.join(maps, f"flicker_{a:05d}_{b_:05d}_{score:04.1f}.jpg")
            cv2.imwrite(fn, np.clip(o, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88]); mapfiles[a] = fn
    if out:
        json.dump(dict(dir=d, first=first, last=last, frames=last - first + 1, seconds=round(el, 1), source=SRC, analysed_at=[AW, AH],
                       worst=round(allrows[0][0], 2) if rows else 0, mean=round(float(allmean), 4), windows=len(rows), thin=THIN,
                       worst_raw=round(max(r[12] for r in rows), 2) if rows else 0,
                       windows_over_1_5=sum(r[0] > 1.5 for r in rows), windows_over_3=sum(r[0] > 3 for r in rows),
                       top=[dict(score=round(r[0], 2), first=r[1], last=r[2], peak=r[8], box=sbox(r[3], r[4]), fired=r[5], of=r[6],
                                 window_mean=round(r[9], 3), blocks_over_1_5=r[10], blocks_over_3=r[11], heatmap=mapfiles.get(r[1]))
                            for r in allrows[:10]],
                       timeline=[dict(first=r[1], last=r[2], worst=round(r[0], 2), box=sbox(r[3], r[4]), fired=r[5]) for r in rows]),
                  open(out, "w"), indent=1)


    return dict(worst=allrows[0][0] if rows else 0.0, worst_raw=max(r[12] for r in rows) if rows else 0.0)


def selftest():
    """A texture panning 2 px a frame: clean, a 48 px patch toggling +-40 (flicker), and dense 3 px rain streaks."""
    import tempfile, contextlib, io
    rng = np.random.default_rng(5)
    tex = cv2.GaussianBlur((rng.random((AH + 40, AW + 120)) * 255).astype(np.uint8), (0, 0), 3)
    tex = cv2.normalize(tex, None, 40, 200, cv2.NORM_MINMAX)
    def run(kind, thin):
        d = tempfile.mkdtemp(prefix="fl_st_")
        for i in range(17):
            im = tex[20:20 + AH, 2 * i:2 * i + AW].astype(np.int16).copy()
            if kind == "flicker": im[300:348, 600:648] += 40 if i % 2 else -40
            if kind == "rain":
                r = np.random.default_rng(100 + i)
                for x, y in zip(r.integers(0, AW - 3, 3000), r.integers(0, AH - 16, 3000)): im[y:y + 15, x:x + 3] += 70   # 3 px wide, as at 720p
            cv2.imwrite(os.path.join(d, f"f_{i:06d}.png"), np.clip(im, 0, 255).astype(np.uint8))
        with contextlib.redirect_stdout(io.StringIO()):
            return main([d, "--quiet"] + (["--thin", str(thin)] if thin else []))
    c = run("clean", 5); f = run("flicker", 5); r0 = run("rain", 0); r3 = run("rain", 5)
    assert c["worst"] < 1.5, c
    assert f["worst"] > 3, f
    assert r0["worst"] > 3 and r3["worst"] < min(3.0, 0.35 * r0["worst"]), (r0, r3)   # under the run_all gate (3)
    print(f"flicker_scan PASS selftest (clean {c['worst']:.2f}; toggling patch {f['worst']:.2f} caught with --thin 5; "
          f"rain streaks {r0['worst']:.2f} raw -> {r3['worst']:.2f} with --thin 5)")


if __name__ == "__main__":
    main()


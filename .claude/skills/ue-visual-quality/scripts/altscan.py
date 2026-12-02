#!/usr/bin/env python3
"""altscan.py: tells a STROBE (z-fighting, reflection pops, a one-frame flash, a pose flipping every frame) from motion.

    python altscan.py <clip.mp4> [--range A,B] [--block 40] [--step 6] [--min 6] [--json out.json]
    python altscan.py --selftest

The picture is cut into blocks (--block px at full size, measured on a quarter-size grey copy). A block ALTERNATES on a
frame when its brightness change flips sign from the frame before and both steps are over --step levels (of 255). Real
motion moves one way for several frames; a strobe goes up-down-up. For each half second it reports the block with the
most alternations when that is --min or more (a block flipping on 6 of 30 frames reads as flicker).
Prints one ALT line per flagged window (t, frames, block x/y in full-size px, count) and ALTSCAN windows=<n> worst=<n>.
Read it beside flicker_scan.py: a flicker_scan window over 3 with no ALT line at that time is motion past the lens (thin
bright lines sweeping, debris), not flicker. Inform only; open the frames of every ALT window.
Needs ffmpeg/ffprobe on the PATH and NumPy.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np


def probe(src):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(o[0]), int(o[1]); num, den = (o[2].split("/") + ["1"])[:2]
    return w, h, float(num) / float(den or 1)


def scan(src, first=0, last=10 ** 9, block=40, step=6.0, least=6):
    w, h, fps = probe(src)
    W, H = max(w // 4 // (block // 4) * (block // 4), block // 4), max(h // 4 // (block // 4) * (block // 4), block // 4)
    b = block // 4
    vf = "select=between(n\\,%d\\,%d),scale=%d:%d,format=gray" % (first, last, W, H)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", vf, "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    fs = W * H; win = max(int(round(fps / 2)), 2)
    prev = prev2 = None
    cnt = np.zeros((H // b, W // b), np.int32); n = first; start = first; flagged = []
    sx, sy = w / float(W), h / float(H)
    def finish_window():
        if cnt.max() >= least:
            i = np.unravel_index(cnt.argmax(), cnt.shape)
            flagged.append((start, n - 1, int(i[1] * b * sx), int(i[0] * b * sy), int(cnt.max())))
    while True:
        buf = p.stdout.read(fs)
        if len(buf) < fs: break
        f = np.frombuffer(buf, np.uint8).reshape(H, W).astype(np.float32).reshape(H // b, b, W // b, b).mean((1, 3))
        if prev is not None and prev2 is not None:
            d1 = prev - prev2; d2 = f - prev
            cnt += ((d1 * d2 < 0) & (np.abs(d1) > step) & (np.abs(d2) > step)).astype(np.int32)
        prev2, prev = prev, f
        n += 1
        if n - start == win:
            finish_window()
            cnt[:] = 0; start = n
    if p.wait():
        raise SystemExit("FFmpeg could not decode the selected frames")
    if n == first:
        raise SystemExit("No frames decoded in the selected range")
    if n > start:
        finish_window()
    return n - first, fps, flagged


def selftest():
    """A 2 s clip: a bar sweeping across (motion) and, from 1.0 s, one block flipping every frame (strobe)."""
    d = tempfile.mkdtemp(); src = os.path.join(d, "t.mp4"); W, H, N = 640, 360, 120
    fr = []
    for i in range(N):
        im = np.full((H, W), 60, np.uint8)
        x = (i * 6) % W; im[:, x:x + 12] = 230                       # motion: a bright bar moving right
        if i >= 60 and i % 2: im[200:280, 400:480] = 200             # strobe: on, off, on ...
        fr.append(im)
    enc = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (W, H), "-r", "60",
                          "-i", "-", "-c:v", "libx264", "-crf", "1", "-pix_fmt", "yuv420p", src], input=b"".join(f.tobytes() for f in fr))
    assert enc.returncode == 0, "ffmpeg encode failed"
    n, fps, flagged = scan(src)
    assert n == N and abs(fps - 60) < 0.01, (n, fps)
    assert flagged and all(s >= 60 for s, *_ in flagged), flagged                # nothing before the strobe starts: the bar is motion
    assert all(380 <= x <= 480 and 180 <= y <= 280 for _, _, x, y, _ in flagged), flagged
    n, _, tail = scan(src, first=60, last=88)
    assert n == 29 and any((s, e) == (60, 88) for s, e, *_ in tail), tail
    try:
        scan(src, first=N, last=N + 10)
    except SystemExit as error:
        assert "No frames decoded" in str(error), error
    else:
        raise AssertionError("expected the empty range to fail")
    print("altscan PASS selftest (moving bar quiet; a block flipping every frame caught at its place and time)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--range"); ap.add_argument("--block", type=int, default=40)
    ap.add_argument("--step", type=float, default=6.0); ap.add_argument("--min", type=int, default=6); ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip .mp4 needed")
    src = a.clip if a.clip.endswith(".mp4") else a.clip + ".mp4"
    first, last = (int(v) for v in a.range.split(",")) if a.range else (0, 10 ** 9)
    n, fps, flagged = scan(src, first, last, a.block, a.step, a.min)
    for s, e, x, y, c in flagged:
        print("ALT t=%.2f frames %d-%d block x=%d y=%d alternations=%d" % (s / fps, s, e, x, y, c))
    print("ALTSCAN frames=%d windows=%d worst=%d" % (n, len(flagged), max([f[4] for f in flagged], default=0)))
    if a.json:
        json.dump({"frames": n, "fps": fps, "windows": [dict(zip(("first", "last", "x", "y", "alternations"), f)) for f in flagged]},
                  open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

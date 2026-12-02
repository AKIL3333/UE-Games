#!/usr/bin/env python3
"""Every cut in a film: is the new shot's first frame the same picture as its second and third? A light, a pose or a
visibility that switches one frame after the cut shows as a first frame that differs from the second far more than the
second from the third (a plaque light and a character's staging that came on a frame late; a set shown empty for one frame).

    python3 check_cuts.py <film.mp4> [--cut 22] [--ratio 2.0] [--band 0.11,0.80] [--fps 30]

Works on the encoded video (grey, 192 x 108). --band keeps only that vertical slice of the picture (fractions of the height):
letterbox bars and caption plaques change at cuts too, so measure the picture between them. --cut is the mean frame difference
(0-255) that counts as a cut. Prints one CUT line per cut (time, frame, the three differences), CUT_POP on each late switch,
and exits 1 if there is any. Needs numpy and ffmpeg (on PATH, or set FFMPEG).
"""
import argparse, os, shutil, subprocess, sys

import numpy as np

W, H = 192, 108


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video"); ap.add_argument("--cut", type=float, default=22.0); ap.add_argument("--ratio", type=float, default=2.0)
    ap.add_argument("--band", default="0,1"); ap.add_argument("--fps", type=float, default=30.0)
    a = ap.parse_args()
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
    raw = subprocess.run([ff, "-loglevel", "error", "-i", a.video, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    b0, b1 = [float(v) for v in a.band.split(",")]
    F = F[:, int(H * b0):int(H * b1), :]
    d = np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))        # d[i] = |F[i+1] - F[i]|
    pops = cuts = 0
    for i in range(1, len(d) - 3):
        # a cut between frame i and i+1: far above the step before it and the new shot's second->third step. Not d[i + 1]:
        # that is the new shot's first->second step, the very pop measured below, so a big late switch would hide its own cut
        if d[i] > a.cut and d[i] > 3.0 * max(d[i - 1], d[i + 2], 1.0):
            c = i + 1; d1, d2 = d[c], d[c + 1]                           # first->second, second->third of the new shot
            pop = d1 > a.ratio * d2 + 1.5; cuts += 1
            print(f"CUT t={c / a.fps:7.2f}s frame={c:5d} cut={d[i]:6.1f} first->second={d1:5.1f} second->third={d2:5.1f}" + ("  CUT_POP" if pop else ""))
            pops += pop
    print(f"CUTS_CHECKED cuts={cuts} pops={pops}")
    sys.exit(1 if pops else 0)


if __name__ == "__main__":
    main()

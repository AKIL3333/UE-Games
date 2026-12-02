#!/usr/bin/env python3
"""Single-frame glitches in a filmed take: a frame that differs sharply from BOTH its neighbours while they agree with
each other (a pop, a one-frame black, a mesh that blinks, a shot that starts a frame late).

    python3 scan_frames.py <frames_dir> [--top 12] [--bar 6.0] [--pattern "f_*.png"]

<frames_dir> holds one image per filmed frame, named so that they sort in order (default f_*.png and f_*.jpg).
Prints the run's mean brightness, the --top worst frames (glitch score = how much the frame differs from the average of
its two neighbours, less how much the neighbours differ from each other, in 0-255 levels), and SUSPECT_FRAMES: every
frame over --bar. A real camera cut also scores; look at each suspect and explain it (a cut is the only allowed jump).
Exit code 0 always (this lists suspects; it does not judge them).

Needs numpy and pillow. Frames are read at 160 x 90 grey, decoded in parallel.
"""
import argparse, glob, os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image


def load(path):
    im = Image.open(path); im.draft("L", (320, 180))
    return np.asarray(im.convert("L").resize((160, 90)), dtype=np.float32) / 255.0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("frames_dir"); ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--bar", type=float, default=6.0, help="glitch score (0-255) above which a frame is listed as a suspect")
    ap.add_argument("--pattern", default=None, help="glob inside the folder (default f_*.png and f_*.jpg)")
    a = ap.parse_args()
    pats = [a.pattern] if a.pattern else ["f_*.png", "f_*.jpg"]
    fs = sorted(sum((glob.glob(os.path.join(a.frames_dir, p)) for p in pats), []))
    if len(fs) < 3: raise SystemExit(f"need at least 3 frames in {a.frames_dir}, found {len(fs)}")
    with ProcessPoolExecutor(max_workers=min(24, os.cpu_count() or 4)) as ex:
        thumbs = list(ex.map(load, fs, chunksize=32))
    means = [t.mean() for t in thumbs]; rows = []
    for i in range(1, len(thumbs) - 1):
        p, c, n = thumbs[i - 1], thumbs[i], thumbs[i + 1]
        spike = np.abs(c - (p + n) / 2).mean(); agree = np.abs(p - n).mean()
        rows.append((spike - agree, spike, agree, i))
    rows.sort(reverse=True)
    print(f"frames={len(fs)} mean_luma={np.mean(means):.3f}")
    for s, sp, ag, i in rows[:a.top]:
        print(f"  frame {i:6d} glitch_score={s * 255:6.2f} differs={sp * 255:6.2f} neighbours_agree={ag * 255:5.2f} "
              f"luma={means[i]:.3f} prev={means[i - 1]:.3f} next={means[i + 1]:.3f}  {os.path.basename(fs[i])}")
    bad = sorted(r[3] for r in rows if r[0] * 255 > a.bar)
    print("SUSPECT_FRAMES", len(bad), bad[:60])


if __name__ == "__main__":
    main()

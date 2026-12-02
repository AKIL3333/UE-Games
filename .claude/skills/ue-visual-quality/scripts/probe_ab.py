#!/usr/bin/env python3
"""Score the same strobing spot across probe films, one film per switch, to find what a one-spot flicker is.

    python3 probe_ab.py <x0,y0,x1,y1> <name>=<frames_dir> [<name>=<frames_dir> ...] [--alt 12]

How to probe: film only the frame window round the fault (-filmfrom/-filmto in the game's autoplay) once per switch (a
render setting, one effect off, one light off, one mesh or group hidden, one material flattened), each into its own folder,
then score them all here on the same box. For every pixel in the box it counts frames that are brighter or darker than BOTH
neighbours by more than --alt levels (a strobe). The switch that drops strobe_px to near nothing names the cause; a strobe
that survives every light, shadow and translucency switch is geometry (two faces in one plane: run check_overlap.py).
The box is in the frames' own pixels. Prints one PROBE line per film. Needs numpy and pillow.
"""
import glob, os, sys

import numpy as np
from PIL import Image


def score(d, box, alt):
    x0, y0, x1, y1 = box
    fs = sorted(glob.glob(os.path.join(d, "f_*.png")) + glob.glob(os.path.join(d, "f_*.jpg")))
    if len(fs) < 3: return None, len(fs)
    a = np.stack([np.asarray(Image.open(f).convert("L"), dtype=np.float32)[y0:y1, x0:x1] for f in fs])
    d1 = a[1:-1] - a[:-2]; d2 = a[1:-1] - a[2:]
    alt_ = np.where(np.sign(d1) == np.sign(d2), np.minimum(abs(d1), abs(d2)), 0)
    return (int((alt_ > alt).sum()), float(alt_.mean()), float(alt_.max())), len(fs)


def main():
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"): print(__doc__); sys.exit(0)
    if len(args) < 2: print(__doc__); sys.exit(2)
    alt = 12.0
    if "--alt" in args: i = args.index("--alt"); alt = float(args[i + 1]); del args[i:i + 2]
    box = [int(v) for v in args[0].split(",")]
    for item in args[1:]:
        name, d = item.split("=", 1) if "=" in item else (os.path.basename(item.rstrip("/")), item)
        s, n = score(d, box, alt)
        if s is None: print(f"PROBE {name:16s} frames={n} (too few)"); continue
        print(f"PROBE {name:16s} frames={n:4d} strobe_px={s[0]:7d} mean_alt={s[1]:6.2f} max={s[2]:4.0f}")


if __name__ == "__main__":
    main()

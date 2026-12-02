#!/usr/bin/env python3
"""The light on the faces of a filmed take, shot by shot: is the lit side bright enough, is anything clipped, are the eye
sockets black, is the background darker than the face?

    python3 face_light.py <frames_dir> <log.txt> [--tag FACE] [--every 6] [--eyes-to-chin-cm 13]

The game logs, for every frame of a face shot, where the eyes and the chin are on screen (project the head's bones through the
camera that rendered the frame; x and y as fractions of the frame, 0-1 from the top left):

    FACE shot=<id> frame=<n> eyes=<x>,<y> chin=<x>,<y>

frame is the index of the saved film frame (f_<n>.png is the n-th sorted file). Every --every-th frame of each shot is sampled:
an ellipse from the brow to the chin (as wide as 0.72 of its height) is the face, a ring round it the background, and a box on
each eye (2.8 x 2 cm, 3.2 cm either side of the point between the eyes, scaled by --eyes-to-chin-cm) the sockets.
Prints per shot: the lit side (90th percentile luma, 0-255), the median, the share of face pixels at 250+ (clipped), the
background's median and the darker eye's lowest median. A board-matched face sat at a lit side of about 90-150 with nothing
clipped and the background darker than the face. Needs numpy and pillow.
"""
import argparse, glob, os, re

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("frames_dir"); ap.add_argument("log"); ap.add_argument("--tag", default="FACE")
    ap.add_argument("--every", type=int, default=6); ap.add_argument("--eyes-to-chin-cm", type=float, default=13.0)
    a = ap.parse_args()
    fs = sorted(glob.glob(os.path.join(a.frames_dir, "f_*.png")) + glob.glob(os.path.join(a.frames_dir, "f_*.jpg")))
    pat = re.compile(r"\b" + re.escape(a.tag) + r"\b.*?shot=(\S+).*?frame=(\d+).*?eyes=(-?[\d.]+),(-?[\d.]+).*?chin=(-?[\d.]+),(-?[\d.]+)")
    by = {}
    for line in open(a.log, errors="ignore"):
        m = pat.search(line)
        if m and int(m.group(2)) < len(fs): by.setdefault(m.group(1), []).append((int(m.group(2)), *map(float, m.group(3, 4, 5, 6))))
    if not by: raise SystemExit(f"no '{a.tag} shot=... frame=... eyes=x,y chin=x,y' lines in {a.log}")
    for shot, L in by.items():
        res = []
        for j, (k, ex, ey, cx, cy) in enumerate(L):
            if j % a.every: continue
            im = np.asarray(Image.open(fs[k]).convert("RGB"), dtype=np.float32); H, W = im.shape[:2]
            Y = im[..., 0] * .2126 + im[..., 1] * .7152 + im[..., 2] * .0722
            top = ey - (cy - ey) * .55; cxm = (ex + cx) * .5; cym = (top + cy) * .5; ry = (cy - top) * .5 * H; rx = ry * .72
            yy, xx = np.mgrid[0:H, 0:W]; d = ((xx - cxm * W) / max(rx, 1)) ** 2 + ((yy - cym * H) / max(ry, 1)) ** 2
            face = Y[d <= 1.0]; ring = Y[(d > 1.6) & (d < 3.2)]
            if face.size < 50: continue
            vx, vy = (cx - ex) * W, (cy - ey) * H; Lp = max(np.hypot(vx, vy), 1.0); pc = Lp / a.eyes_to_chin_cm; ux, uy = -vy / Lp, vx / Lp
            sock = []
            for sd in (-1, 1):
                sx, sy = ex * W + sd * ux * 3.2 * pc, ey * H + sd * uy * 3.2 * pc
                b = Y[max(0, int(sy - 1.0 * pc)):int(sy + 1.0 * pc) + 1, max(0, int(sx - 1.4 * pc)):int(sx + 1.4 * pc) + 1]
                sock.append(np.median(b) if b.size else 0)
            res.append((np.percentile(face, 90), np.median(face), 100 * (face >= 250).mean(), np.median(ring) if ring.size else 0, min(sock), max(sock)))
        if res:
            r = np.array(res)
            print(f"FACE shot={shot:>6} frames={len(res):3d}  lit_side(p90) {r[:, 0].min():5.1f}-{r[:, 0].max():5.1f}  median {r[:, 1].mean():5.1f}  "
                  f"clipped {r[:, 2].max():4.1f}%  background {r[:, 3].mean():5.1f}  sockets {r[:, 4].min():5.1f} (other eye {r[:, 5].min():5.1f})")


if __name__ == "__main__":
    main()

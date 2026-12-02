#!/usr/bin/env python3
"""A grid of consecutive close-up crops from a filmed take, for judging fast small motion frame by frame (fingers on a
grip, a foot planting, a cloth edge, a blink): 16 frames side by side show a twitch or a pop that playback hides.

    python3 crop_grid.py <frames_dir | video.mp4> <first_frame> <x0,y0,x1,y1> <out.jpg> [--count 16] [--cols 4] [--tile 440]

The box is in the frames' own pixels; it is widened to the tiles' 4:3 shape and padded 20 px. From a video, frames are
counted from 0. Each tile is labelled with its frame number. To follow a moving subject, log its screen box from the game
every frame and call this once per stretch with that box. Needs numpy and opencv-python.
"""
import argparse, glob, os

import cv2
import numpy as np


def frames_from(src, first, count):
    if os.path.isdir(src):
        fs = sorted(glob.glob(os.path.join(src, "f_*.png")) + glob.glob(os.path.join(src, "f_*.jpg")))
        for i in range(first, min(first + count, len(fs))): yield i, cv2.imread(fs[i])
        return
    cap = cv2.VideoCapture(src); cap.set(cv2.CAP_PROP_POS_FRAMES, first); i = first
    while i < first + count:
        ok, img = cap.read()
        if not ok: break
        yield i, img; i += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src"); ap.add_argument("first", type=int); ap.add_argument("box"); ap.add_argument("out")
    ap.add_argument("--count", type=int, default=16); ap.add_argument("--cols", type=int, default=4); ap.add_argument("--tile", type=int, default=440)
    a = ap.parse_args()
    x0, y0, x1, y1 = [float(v) for v in a.box.split(",")]
    tw, th = a.tile, a.tile * 3 // 4
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; hw = max(x1 - x0, (y1 - y0) * tw / th) / 2 + 20; hh = hw * th / tw
    tiles = []
    for i, img in frames_from(a.src, a.first, a.count):
        X0, Y0 = int(max(0, cx - hw)), int(max(0, cy - hh)); X1, Y1 = int(min(img.shape[1], cx + hw)), int(min(img.shape[0], cy + hh))
        c = cv2.resize(img[Y0:Y1, X0:X1], (tw, th), interpolation=cv2.INTER_CUBIC)
        cv2.putText(c, "f%d" % i, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1); tiles.append(c)
    if not tiles: raise SystemExit("no frames read")
    while len(tiles) % a.cols: tiles.append(np.zeros((th, tw, 3), np.uint8))
    grid = np.vstack([np.hstack(tiles[r:r + a.cols]) for r in range(0, len(tiles), a.cols)])
    cv2.imwrite(a.out, grid, [cv2.IMWRITE_JPEG_QUALITY, 88]); print(a.out, "frames", a.first, "to", a.first + len(tiles) - 1)


if __name__ == "__main__":
    main()

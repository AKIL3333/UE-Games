#!/usr/bin/env python3
"""A HUD portrait texture cut from a render of the character: the head found in the render, cropped square, set in a disc on
a dark ground with a soft ring in the character's colour.

    python3 make_portrait.py <render.png> <out.png> [--size 384] [--ring 255,150,40] [--ground 30,22,52,10,9,26]
                             [--zoom 2.6] [--side PX] [--margin 0.12] [--threshold 24]

<render.png> is the character rendered alone on a black (or transparent) ground: from Blender (render_portrait.py) or from the
game's stills. The head is the bright region nearest the top; the crop is a square --zoom times the head's width (measured in
the top 8 % of the frame below the head's top), with --margin of it above the head; --side sets the crop size in pixels. Keep every
render a texture is cut from in RawAssets/generated/<kit>/src and point the script there: a later review render overwrote a
source once, and the rebuilt kit's portrait no longer matched the shipped one. A texture made from a render of a licensed
model carries that model's licence in the ledger. Needs numpy and pillow.
"""
import argparse

import numpy as np
from PIL import Image


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("--size", type=int, default=384)
    ap.add_argument("--ring", default="255,150,40"); ap.add_argument("--ground", default="30,22,52,10,9,26")
    ap.add_argument("--margin", type=float, default=0.12); ap.add_argument("--threshold", type=float, default=24)
    ap.add_argument("--zoom", type=float, default=2.6); ap.add_argument("--side", type=int)
    a = ap.parse_args()
    im = Image.open(a.src).convert("RGBA"); rgba = np.asarray(im).astype(np.float32)
    rgb = rgba[..., :3] * (rgba[..., 3:4] / 255.0)
    on = (rgb @ np.array([0.3, 0.59, 0.11], np.float32)) > a.threshold
    if not on.any(): raise SystemExit("nothing brighter than --threshold in the render")
    rows = np.where(on.any(axis=1))[0]; y0 = int(rows[0])
    band = on[y0:y0 + max(8, int(0.08 * rgb.shape[0]))]; _, xs = np.nonzero(band); cx = int(np.median(xs))
    head_w = int(xs.max() - xs.min() + 1)
    side = int(min(rgb.shape[0], rgb.shape[1], a.side or max(64, head_w * a.zoom)))
    top = max(0, int(y0 - side * a.margin)); left = int(np.clip(cx - side // 2, 0, rgb.shape[1] - side))
    N = a.size
    face = np.asarray(Image.fromarray(rgb[top:top + side, left:left + side].clip(0, 255).astype(np.uint8)).resize((N, N), Image.LANCZOS), np.float32) / 255.0
    # the figure's mask: the render's own alpha when it has one, else a soft mask from brightness over the black ground
    if (rgba[..., 3] < 255).any(): m = rgba[..., 3] / 255.0
    else: m = np.clip(((rgb @ np.array([0.3, 0.59, 0.11], np.float32)) - a.threshold * 0.5) / max(a.threshold, 1.0), 0, 1)
    msk = np.asarray(Image.fromarray((m[top:top + side, left:left + side] * 255).astype(np.uint8)).resize((N, N), Image.LANCZOS), np.float32)[..., None] / 255.0
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); r = np.hypot(xx - N / 2 + 0.5, yy - N / 2 + 0.5) / (N / 2)
    g = [float(v) / 255.0 for v in a.ground.split(",")]; g_in, g_out = np.array(g[:3]), np.array(g[3:])
    ground = g_in + (g_out - g_in) * np.clip(r[..., None], 0, 1)
    inner = np.clip((0.9 - r) / 0.08, 0, 1)[..., None]
    col = np.clip(ground * (1 - msk * inner) + face * msk * inner, 0, 1)
    rc = np.array([float(v) for v in a.ring.split(",")], np.float32) / 255.0
    band = np.exp(-((r - 0.93) / 0.016) ** 2); glow = np.exp(-((r - 0.93) / 0.06) ** 2) * 0.55
    col = np.clip(col * (1 - band[..., None]) + rc * band[..., None] + rc * glow[..., None] * 0.6, 0, 1)
    alpha = np.clip((1.0 - r) / 0.012, 0, 1) * np.where(r > 0.95, np.clip(glow / 0.55 * 1.4, 0, 1), 1.0)
    Image.fromarray((np.dstack([col, alpha]) * 255 + 0.5).astype(np.uint8)).save(a.out, optimize=True)
    print("PORTRAIT", a.src, "head top", y0, "centre x", cx, "crop", side, "->", a.out)


if __name__ == "__main__":
    main()

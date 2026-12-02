#!/usr/bin/env python3
"""Bleed each hair card's own colour into the empty texels of its texture, so mipmaps never fade the cards to white.

    python3 fix_hair_bleed.py <texture.png | glob> ... [--alpha 0.35] [--steps 48] [--out-dir DIR]

Hair-card textures keep white (or any) RGB where alpha is zero; mipmaps then average that into every card edge, and hair seen
from behind reads as a light woven net, every card with a white fringe. This pushes the cards' colour outward into the empty
texels (a nearest-colour dilation, one texel a step), fills whatever is still empty with the mean hair colour, and blends the
soft edge texels (0 < alpha <= --alpha) toward the dilated colour. Alpha is untouched. Writes in place unless --out-dir.
Run it on every texture with cut-out cards (hair, beards, fur, manes, feathers, foliage). Needs numpy and pillow.
"""
import argparse, glob, os

import numpy as np
from PIL import Image


def bleed(path, out, thr=0.35, steps=48):
    a = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0
    rgb, al = a[..., :3].copy(), a[..., 3]
    known = al > thr
    if known.mean() < 0.01: return "skipped (almost no opaque texels)"
    filled = known.copy(); col = rgb * known[..., None]
    for _ in range(steps):
        if filled.all(): break
        acc = np.zeros_like(col); cnt = np.zeros(al.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.roll(col * filled[..., None], dy, 0), dx, 1); cnt += np.roll(np.roll(filled.astype(np.float32), dy, 0), dx, 1)
        grow = (~filled) & (cnt > 0)
        col[grow] = acc[grow] / cnt[grow][:, None]; filled |= grow
    col[~filled] = rgb[known].mean(0)
    edge = (al > 0) & ~known; w = (al[edge] / thr)[:, None]
    res = col.copy(); res[known] = rgb[known]; res[edge] = rgb[edge] * w + col[edge] * (1 - w)
    Image.fromarray((np.clip(np.dstack([res, al]), 0, 1) * 255 + .5).astype(np.uint8)).save(out)    # 4 channels: RGBA
    return "bled"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("inputs", nargs="+"); ap.add_argument("--alpha", type=float, default=0.35); ap.add_argument("--steps", type=int, default=48)
    ap.add_argument("--out-dir")
    a = ap.parse_args()
    files = sorted(set(sum((glob.glob(p) if any(c in p for c in "*?[") else [p] for p in a.inputs), [])))
    if not files: raise SystemExit("no textures matched")
    for p in files:
        out = os.path.join(a.out_dir, os.path.basename(p)) if a.out_dir else p
        if a.out_dir: os.makedirs(a.out_dir, exist_ok=True)
        print(bleed(p, out, a.alpha, a.steps), p, "->" if a.out_dir else "", out if a.out_dir else "")


if __name__ == "__main__":
    main()

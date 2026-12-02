#!/usr/bin/env python3
"""Offline preview of a flame card material, to tune its look in seconds instead of a round trip through Unreal.

    python3 flame_preview.py <out.png> [variant ...] [--mask T_FlameMask.png] [--noise T_Noise.png] [--variants my_variants.json]

It evaluates flame-card maths like the material's (scrolling noise distorts a flame-shape mask; tongues are carved from rising
noise in the upper part only; colour ramps by heat from a deep red edge through orange and gold to warm white at the root; the
card's top quarter stays empty) over two backgrounds a flame is often seen against (a pale robe, a dusk sky), at three moments,
and tone-maps with an ACES fit at exposure ~1, so a colour that bleaches to white or cream in the game bleaches here too.
Rows are variants, columns the backgrounds and moments.

  --mask   an RGB texture: R the flame's body, G its hot core (the material's own mask). Default: a procedural teardrop.
  --noise  an RGBA tiling noise: R and G two octaves. Default: procedural value noise.
  --variants  a JSON object {name: {param: value}} merged over the built-in ones (see BASE below for every parameter).
Copy the maths of your own material into flame() when it differs; the point is the same numbers on the same textures.
Calibrate colours as final emissive values: a vivid orange body (255, 140, 30) needs about (2.6, 0.26, 0.012) at exposure ~1;
warm white only at the root, about (4.5, 1.6, 0.5). Needs numpy and pillow.
"""
import json
import sys

import numpy as np
from PIL import Image


def procedural_noise(n=256, seed=7):
    """tiling noise: white noise low-passed in the frequency domain (periodic by construction), one band per channel"""
    rng = np.random.default_rng(seed); out = np.zeros((n, n, 4), np.float32)
    f = np.fft.fftfreq(n) * n; r = np.hypot(f[None, :], f[:, None])
    for ch, cut in enumerate((6.0, 12.0, 3.0, 24.0)):
        F = np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-(r / cut) ** 2)
        g = np.real(np.fft.ifft2(F)); g = (g - g.min()) / max(g.max() - g.min(), 1e-9)
        out[..., ch] = g
    return out


def procedural_mask(w=128, h=256):
    v, u = np.mgrid[0:h, 0:w].astype(np.float32); u = (u + .5) / w - .5; v = (v + .5) / h
    width = 0.42 * np.clip(v, 0, 1) ** 0.65                       # narrow tip at the top (v=0), wide root at the bottom
    body = np.clip(1 - np.abs(u) / np.maximum(width, 1e-3), 0, 1) * np.clip((1 - v) / 0.12, 0, 1) ** 0.5
    core = np.clip(1 - np.abs(u) / np.maximum(width * 0.45, 1e-3), 0, 1) * np.clip((v - 0.45) / 0.4, 0, 1)
    return np.dstack([body, core, np.zeros_like(body)]).astype(np.float32)


def load(path, mode, fallback):
    return np.asarray(Image.open(path).convert(mode), np.float32) / 255.0 if path else fallback


def sample(tex, u, v, wrap=True):
    """bilinear sample at UV (u right, v down), like a material TextureSample with a wrap or clamp sampler"""
    h, w = tex.shape[:2]
    x = u * w - .5; y = v * h - .5
    if wrap: x = np.mod(x, w); y = np.mod(y, h)
    else: x = np.clip(x, 0, w - 1); y = np.clip(y, 0, h - 1)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = x - x0; fy = y - y0
    x1 = (x0 + 1) % w if wrap else np.minimum(x0 + 1, w - 1); y1 = (y0 + 1) % h if wrap else np.minimum(y0 + 1, h - 1)
    x0 %= w; y0 %= h
    a = tex[y0, x0]; b = tex[y0, x1]; c = tex[y1, x0]; d = tex[y1, x1]
    fx = fx[..., None]; fy = fy[..., None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def sat(x): return np.clip(x, 0.0, 1.0)
def smooth(x, a, b): t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def aces(x): return sat((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14))


def flame(P, t, MASK, NOISE, seed=1.37, W=180, H=260):
    """(emissive rgb, opacity) for a card W x H pixels (u right, v down from the card's top)"""
    v, u = np.mgrid[0:H, 0:W].astype(np.float32); u = (u + .5) / W; v = (v + .5) / H
    head = P["head"]; vf = (v - head) / (1 - head); vfc = sat(vf); up = 1 - vfc               # the top quarter stays empty
    n1 = sample(NOISE, u * P["s1"][0] + seed * .37, v * P["s1"][1] + t * P["r1"] + seed)[..., 0]
    n2 = sample(NOISE, u * P["s2"][0] + t * .05 + seed * .71, v * P["s2"][1] + t * P["r2"])[..., 1]
    d = (n1 + .5 * n2 - .75) * P["dist"] * up ** 1.4                                            # churn grows toward the tip
    fm = sample(MASK, u + d, sat(vf + d * .4), wrap=False)
    body = fm[..., 0]; core = fm[..., 1]
    roomy = smooth(vf, -.02, .12)
    cut = lerp(P["cut0"], P["cut1"], up ** 1.2)
    lick = sat((n1 * .6 + n2 * .4 - cut) * P["lickc"])
    region = smooth(up, P.get("reg0", -1.0), P.get("reg1", 0.0))                                # tongues only in the upper part
    shape = sat(body * P["bodyk"]) * lerp(1.0, lick, P["lickw"] * region) * roomy
    heat = sat(body * P.get("hb", .7) + core * P.get("hc", .6) + (n2 - .5) * P.get("hn", 0.0))
    col = lerp(np.array(P["edge"]), np.array(P["mid"]), sat(heat * 1.7)[..., None])
    col = lerp(col, np.array(P["gold"]), sat((heat - .5) * 2.4)[..., None])
    col = lerp(col, np.array(P["white"]), (sat((core - P.get("wc", .72)) * 3.5) * smooth(vf, P.get("wv", 0.0), 1.0))[..., None])
    hot = (P["base"] + sat((core - .6) * 2.5) * P["coreboost"])[..., None]
    return col * hot * P["gain"], sat(shape * P["opk"])


BASE = dict(head=.24, s1=(1.1, .7), r1=.55, s2=(2.2, 1.3), r2=1.0, dist=.15, cut0=.16, cut1=.56, lickc=2.3, lickw=.9, bodyk=1.35,
            edge=(.62, .08, .01), mid=(1.0, .34, .05), gold=(1.0, .66, .22), white=(1.0, .90, .65), base=.85, coreboost=.9, gain=1.1, opk=1.3)
VARIANTS = {
    "soft": dict(),
    "tongues": dict(cut0=.0, cut1=.55, lickc=3.0, lickw=1.0, reg0=.05, reg1=.6, bodyk=2.2, hb=.5, hc=.45, hn=.7, wc=.88, wv=.75, s1=(1.3, .6),
                    s2=(2.6, 1.2), edge=(.6, .06, .0), mid=(1.0, .28, .03), gold=(1.0, .5, .1), white=(1.0, .78, .42), gain=2.1, opk=2.0, base=.95, coreboost=1.6),
    "red-heavy": dict(cut0=.0, cut1=.55, lickc=3.0, lickw=1.0, reg0=.05, reg1=.6, bodyk=2.2, hb=.5, hc=.45, hn=.7, wc=.9, wv=.8, s1=(1.3, .6),
                      s2=(2.6, 1.2), edge=(.6, .05, .0), mid=(1.0, .24, .02), gold=(1.0, .42, .07), white=(1.0, .70, .35), gain=2.1, opk=2.0, base=.95, coreboost=1.0),
}


def main():
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"): print(__doc__); sys.exit(0)
    if not args: print(__doc__); sys.exit(2)
    opts = {}
    for k in ("--mask", "--noise", "--variants"):
        if k in args: i = args.index(k); opts[k] = args[i + 1]; del args[i:i + 2]
    if "--variants" in opts: VARIANTS.update(json.load(open(opts["--variants"])))
    MASK = load(opts.get("--mask"), "RGB", None); MASK = procedural_mask() if MASK is None else MASK
    NOISE = load(opts.get("--noise"), "RGBA", None); NOISE = procedural_noise() if NOISE is None else NOISE
    out = args[0]; names = args[1:] or list(VARIANTS)
    bgs = [np.array([.85, .80, .70]) ** 2.2, np.array([.62, .55, .50]) ** 2.2]          # pale robe, dusk sky (display -> linear)
    rows = []
    for nm in names:
        P = dict(BASE, **VARIANTS[nm]); tiles = []
        for bg in bgs:
            for t in (0.0, 0.37, 0.81):
                e, a = flame(P, t, MASK, NOISE)
                lin = e * a[..., None] + bg[None, None, :] / .8 * (1 - a[..., None])
                tiles.append(aces(lin * .8) ** (1 / 2.2))
        rows.append(np.hstack(tiles))
    Image.fromarray((sat(np.vstack(rows)) * 255).astype(np.uint8)).save(out)
    print("wrote", out, "rows:", names)


if __name__ == "__main__":
    main()

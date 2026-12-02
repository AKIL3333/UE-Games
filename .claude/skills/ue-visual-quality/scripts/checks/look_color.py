#!/usr/bin/env python3
"""Does a shot window hold the target look's colour: saturation, hue spread, palette share?

    python look_color.py <clip prefix|clip.mp4|frames dir> --frames a-b [--frames c-d ...]
        [--sat-min S] [--hue-spread-min H] [--palette '#rrggbb:share,...'] [--palette-tol T] [--step K] [--json out]
    python look_color.py --selftest

Per window (frames a-b inclusive, every --step'th frame, default ~24 frames per window, at 480x270), pixels pooled:
- sat: mean HSV saturation (0-1) over pixels whose luma (Rec.601, 0-255) is above LUMA_FLOOR (16; crushed blacks
  carry no colour and would read as noise).
- hue_spread: CIRCULAR STANDARD DEVIATION of hue, deg = sqrt(-2 ln R) of the mean unit hue vector, over saturated
  pixels (S >= 0.25, above the luma floor), capped at 180. One hue ~0-15; two opposite hues (magenta + cyan) -> 180.
  Under 1 % saturated pixels -> 0 (no colour to spread).
- palette: per target hex, the share of above-floor pixels within deltaE76 (CIE Lab) --palette-tol (default 20) of it;
  achieved vs target share printed. A target is met when achieved >= PAL_FRAC (0.5) x target share (screen shares in
  a look are approximate; half the share still reads as that colour).
PASS/FAIL per target given (sat, hue spread, each palette colour) in every window; targets not given are N/A. Nothing
given -> N/A (exit 0, metrics still printed). JSON: <prefix>_look_color.json (or <dir>/look_color.json).
"""
import argparse, math, os, shutil, sys, tempfile
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C

LUMA_FLOOR, SAT_HUE, PAL_FRAC, SIZE = 16, 0.25, 0.5, (480, 270)


def hex_lab(h):
    h = h.strip().lstrip("#")
    bgr = np.array([[[int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]]], np.float32) / 255
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab)[0, 0]


def parse_palette(s):
    out = []
    for part in (s or "").split(","):
        if part.strip():
            h, sh = part.split(":"); out.append((h.strip(), float(sh)))
    return out


def measure(ims, palette, tol):
    """ims: list of BGR uint8 -> dict sat, hue_spread, sat_px_share, palette [(hex, target, achieved)], or None."""
    px = np.concatenate([im.reshape(-1, 3) for im in ims])[None]  # 1 x N x 3
    luma = cv2.cvtColor(px, cv2.COLOR_BGR2GRAY)[0]
    keep = luma > LUMA_FLOOR
    if keep.sum() < 100: return None
    hsv = cv2.cvtColor(px, cv2.COLOR_BGR2HSV_FULL)[0][keep].astype(np.float32)
    s = hsv[:, 1] / 255; sel = s >= SAT_HUE
    if sel.mean() < 0.01: spread = 0.0
    else:
        a = hsv[sel, 0] / 256 * 2 * math.pi; R = math.hypot(np.cos(a).mean(), np.sin(a).mean())
        spread = min(180.0, math.degrees(math.sqrt(-2 * math.log(max(R, 1e-9)))))
    lab = cv2.cvtColor(px[:, keep].astype(np.float32) / 255, cv2.COLOR_BGR2Lab)[0]
    pal = [(h, t, float((np.linalg.norm(lab - hex_lab(h), axis=1) <= tol).mean())) for h, t in palette]
    return {"sat": float(s.mean()), "hue_spread": spread, "sat_px_share": float(sel.mean()), "palette": pal}


def judge(m, a):
    """-> (targets {name: PASS|FAIL|N/A}, text)."""
    t = {"sat": "N/A" if a.sat_min is None else "PASS" if m["sat"] >= a.sat_min else "FAIL",
         "hue_spread": "N/A" if a.hue_spread_min is None else "PASS" if m["hue_spread"] >= a.hue_spread_min else "FAIL"}
    txt = [f"sat {m['sat']:.2f}" + (f" (min {a.sat_min})" if a.sat_min is not None else ""),
           f"hue_spread {m['hue_spread']:.0f}deg" + (f" (min {a.hue_spread_min})" if a.hue_spread_min is not None else "")]
    for h, tgt, got in m["palette"]:
        t["pal " + h] = "PASS" if got >= PAL_FRAC * tgt else "FAIL"; txt.append(f"{h} {got:.2f}/{tgt:.2f}")
    return t, ", ".join(txt)


def run(a):
    src = a.clip; isdir = os.path.isdir(src)
    out = a.json or (os.path.join(src, "look_color.json") if isdir else C.prefix(src) + "_look_color.json")
    wins, any_fail, any_target, lines = [], False, False, []
    for w in a.frames:
        f0, f1 = C.frame_range(w); step = a.step or max(1, (f1 - f0 + 1) // 24)
        ims = [cv2.resize(im, SIZE, interpolation=cv2.INTER_AREA) for _, im in C.frames_any(src, f0, f1, step)]
        m = measure(ims, a.pal, a.palette_tol) if ims else None
        if m is None:
            wins.append({"frames": w, "status": "N/A", "note": "no frames / all dark"}); lines.append(f"{w}: no frames"); continue
        t, txt = judge(m, a)
        st = "FAIL" if "FAIL" in t.values() else "PASS" if "PASS" in t.values() else "N/A"
        any_fail |= st == "FAIL"; any_target |= st != "N/A"
        wins.append({"frames": w, "status": st, "targets": t, "n_frames": len(ims), **m}); lines.append(f"{w}: {txt} {st}")
    return C.result("LOOK_COLOR", not any_fail, "; ".join(lines),
                    {"hue_spread_metric": "circular std deg", "palette_tol_deltaE76": a.palette_tol, "pal_frac": PAL_FRAC,
                     "windows": wins}, out, na=not any_target)


def selftest():
    rng = np.random.default_rng(1); H, W = 270, 480
    def hsv_img(hues, s, v):  # vertical stripes of the given hues (deg)
        im = np.zeros((H, W, 3), np.uint8)
        for k, h in enumerate(hues):
            im[:, k * W // len(hues):(k + 1) * W // len(hues)] = (int(h / 360 * 255), int(s * 255), int(v * 255))
        im = cv2.cvtColor(im, cv2.COLOR_HSV2BGR_FULL)
        return np.clip(im.astype(int) + rng.integers(-6, 7, im.shape), 0, 255).astype(np.uint8)
    grey = hsv_img([30], 0.06, 0.6)                                     # desaturated
    orange = hsv_img([25, 30, 35], 0.85, 0.8)                           # one hue
    neon = hsv_img([300, 185, 230, 320, 175], 0.9, 0.9); neon[:60] = 8  # magenta / cyan / blue + crushed sky
    A = lambda **k: argparse.Namespace(**{"sat_min": 0.35, "hue_spread_min": 40.0, "pal": [], "palette_tol": 20.0, **k})
    pal = parse_palette("#ff00ff:0.2,#00ffff:0.2")
    tg, _ = judge(measure([grey], [], 20.0), A()); assert tg["sat"] == "FAIL", tg
    tg, _ = judge(measure([orange], [], 20.0), A()); assert tg["sat"] == "PASS" and tg["hue_spread"] == "FAIL", tg
    tg, _ = judge(measure([orange], pal, 20.0), A(pal=pal)); assert tg["pal #ff00ff"] == "FAIL", tg
    tg, txt = judge(measure([neon], pal, 30.0), A(pal=pal, palette_tol=30.0))
    assert set(tg.values()) == {"PASS"}, (tg, txt)
    d = tempfile.mkdtemp()  # end to end through the frames-dir loader and the CLI
    for i in range(10): cv2.imwrite(os.path.join(d, f"f_{i:06d}.png"), grey if i < 5 else neon)
    j = ["--json", os.path.join(d, "o.json")]
    assert main([d, "--frames", "5-9", "--sat-min", "0.35", "--hue-spread-min", "40"] + j) == 0
    assert main([d, "--frames", "0-4", "--sat-min", "0.35"] + j) == 1
    assert main([d, "--frames", "0-4"] + j) == 0  # no targets: N/A
    shutil.rmtree(d, ignore_errors=True)
    print("look_color PASS selftest (grey and one-hue frames fail, multi-hue neon passes, palette miss caught, N/A without targets)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--frames", action="append", default=[])
    ap.add_argument("--sat-min", type=float); ap.add_argument("--hue-spread-min", type=float)
    ap.add_argument("--palette", default=""); ap.add_argument("--palette-tol", type=float, default=20.0)
    ap.add_argument("--step", type=int, default=0); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.clip or not a.frames: ap.error("clip and --frames a-b are required")
    a.pal = parse_palette(a.palette)
    return run(a)


if __name__ == "__main__":
    sys.exit(main())

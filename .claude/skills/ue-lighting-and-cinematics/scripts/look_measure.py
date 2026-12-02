#!/usr/bin/env python3
"""Look numbers per still (references/exposure-grade-and-atmosphere.md §1): median and p90 luma (0-255, Rec.709), mean HSV
saturation, near-white share (luma > .85 and saturation < .15), blue/red ratio of channel means.
look_measure.py <png or dir>... [--csv out.csv] [--sheet out.jpg]   (sheet: 4 columns, the numbers on each tile)"""
import glob, os, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw

def measure(path):
    a = np.asarray(Image.open(path).convert("RGB").resize((480, 270), Image.NEAREST), dtype=np.float32) / 255.0
    y = a @ np.array([.2126, .7152, .0722], np.float32)
    mx, mn = a.max(2), a.min(2); s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    return {"median": float(np.median(y) * 255), "p90": float(np.percentile(y, 90) * 255), "sat": float(s.mean()),
            "nearwhite_pct": float(((y > .85) & (s < .15)).mean() * 100), "b_over_r": float(a[..., 2].mean() / max(a[..., 0].mean(), 1e-4))}

def opt(k): return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None

if __name__ == "__main__":
    t = np.zeros((4, 4, 3), np.uint8); t[:2] = 255; tp = os.path.join(tempfile.gettempdir(), "_lm.png"); Image.fromarray(t).save(tp)
    m = measure(tp); assert abs(m["nearwhite_pct"] - 50) < 1 and m["p90"] > 250, m
    av = sys.argv[1:]; args = [x for i, x in enumerate(av) if not x.startswith("--") and (i == 0 or not av[i - 1].startswith("--"))]
    files = [f for x in args for f in (sorted(glob.glob(x + "/*.png")) if os.path.isdir(x) else [x])]
    rows = ["name,median,p90,sat,nearwhite_pct,b_over_r"]
    for f in files:
        m = measure(f); rows.append("%s,%.0f,%.0f,%.2f,%.1f,%.2f" % (os.path.basename(f)[:-4], m["median"], m["p90"], m["sat"], m["nearwhite_pct"], m["b_over_r"]))
    print("\n".join(rows))
    if opt("--csv"): open(opt("--csv"), "w").write("\n".join(rows) + "\n")
    if opt("--sheet"):
        W, H = 480, 270; sh = Image.new("RGB", (W * 4, H * ((len(files) + 3) // 4)), (20, 20, 20)); d = ImageDraw.Draw(sh)
        for i, (f, r) in enumerate(zip(files, rows[1:])):
            x, y = W * (i % 4), H * (i // 4); sh.paste(Image.open(f).convert("RGB").resize((W, H)), (x, y))
            d.rectangle((x, y + H - 16, x + W, y + H), fill=(0, 0, 0)); d.text((x + 4, y + H - 14), r, fill=(255, 255, 0))
        sh.save(opt("--sheet"), quality=85)

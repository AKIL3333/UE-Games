#!/usr/bin/env python3
"""Contact sheet of a filmed run, each tile labelled with its video time (m:ss.s, from frames.csv; else frame / 30).
    sheet.py <frames_dir> <out.jpg> <cols> <width> [i j k ...]     frame indices (negative from the end); default 8 evenly spaced
    sheet.py <frames_dir> <out_prefix> <cols> <width> --every <secs> [--rows <n>]   one frame per <secs>, cols x rows a sheet
The label is drawn with PIL (no ffmpeg drawtext escaping)."""
import csv, glob, os, sys
from PIL import Image, ImageDraw, ImageFont


def label(secs): return "%d:%04.1f" % (int(secs // 60), secs % 60)
assert label(75.25) == "1:15.2" and label(3.0) == "0:03.0"


def main(a):
    d, out, cols, w = a[0], a[1], int(a[2]), int(a[3]); rest = a[4:]
    fs = sorted(glob.glob(d + "/f_*.png")); h = w * 9 // 16
    times = []
    if os.path.exists(d + "/frames.csv"):
        times = [float(r["video_seconds"]) for r in csv.DictReader(open(d + "/frames.csv"))]
    t_of = lambda i: times[i] if i < len(times) else i / 30.0
    if "--every" in rest:
        step = float(rest[rest.index("--every") + 1]); rows = int(rest[rest.index("--rows") + 1]) if "--rows" in rest else 5
        idx = [i for i in range(len(fs)) if i == 0 or int(t_of(i) / step) != int(t_of(i - 1) / step)]
        pages = [idx[k:k + cols * rows] for k in range(0, len(idx), cols * rows)]
        outs = ["%s_%02d.jpg" % (out, n + 1) for n in range(len(pages))]
    else:
        idx = [int(x) if int(x) >= 0 else len(fs) + int(x) for x in rest] or list(range(0, len(fs), max(1, len(fs) // 8)))
        pages = [[i for i in idx if 0 <= i < len(fs)]]; outs = [out]
    try: font = ImageFont.load_default(size=max(12, w // 14))
    except TypeError: font = ImageFont.load_default()
    for page, o in zip(pages, outs):
        s = Image.new("RGB", (w * cols, h * ((len(page) + cols - 1) // cols)))
        for k, i in enumerate(page):
            x, y = (k % cols) * w, (k // cols) * h
            s.paste(Image.open(fs[i]).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
            t = label(t_of(i)); dr = ImageDraw.Draw(s); bx = dr.textbbox((x + 6, y + 4), t, font=font)
            dr.rectangle((bx[0] - 3, bx[1] - 2, bx[2] + 3, bx[3] + 2), fill=(0, 0, 0)); dr.text((x + 6, y + 4), t, font=font, fill=(255, 255, 255))
        s.save(o, quality=90); print("sheet", o, "frames", len(fs), "shown", page)


if __name__ == "__main__": main(sys.argv[1:])

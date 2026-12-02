#!/usr/bin/env python3
"""master.py: level game sounds without adding clicks. Removes DC, trims the silent lead-in, fades the tail, measures the
loudness (ITU-R BS.1770, pyloudnorm) and applies ONE linear gain, so the waveform is never reshaped. A dynamic loudness
normaliser (ffmpeg loudnorm in its default mode) rides the gain inside the sound and can add clicks; this never does.

Sounds too short to measure (under 0.4 s, or measured -inf) are levelled by peak instead. If the loudness target would push
the peak over the ceiling, the gain stops at the ceiling and the line says so (LIMITED): turn the sound down in the game's
mix, or let the master stay quieter, rather than clip it.

  python master.py in.wav [more.wav ...] -o mastered/ [--lufs -18] [--peak -1] [--short-peak -6] [--fade 0.12] [--loop]
--loop keeps loops and beds whole: no lead-in trim and no tail fade, which would leave a gap or a dip at the seam.
prints one line per file:  MASTER <name> mode=lufs|peak|LIMITED in=<LUFS> gain=<dB> out=<LUFS> peak=<dBFS> secs=<s>
and writes mastered/<name>.wav (24-bit) plus mastered/master.json with the same numbers."""
import argparse, json, os
import numpy as np, soundfile as sf
import pyloudnorm as pyln


def db(x):
    return 20 * np.log10(max(float(x), 1e-12))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav", nargs="+")
    ap.add_argument("-o", "--out", default="mastered")
    ap.add_argument("--lufs", type=float, default=-18.0, help="loudness target for effects (music beds often sit lower)")
    ap.add_argument("--peak", type=float, default=-1.0, help="peak ceiling, dBFS")
    ap.add_argument("--short-peak", type=float, default=-6.0, help="peak target for sounds too short to measure")
    ap.add_argument("--fade", type=float, default=0.12, help="tail fade, seconds")
    ap.add_argument("--loop", action="store_true", help="loops and beds: no lead-in trim, no tail fade")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rec = {}
    for path in a.wav:
        y, sr = sf.read(path, always_2d=True)
        y = y - y.mean(axis=0, keepdims=True)                           # DC
        if not a.loop:
            env = np.abs(y).max(axis=1)
            on = np.where(env > 10 ** (-60 / 20))[0]
            if len(on):
                y = y[max(on[0] - int(0.002 * sr), 0):]                 # keep 2 ms before the first sound
        n = 0 if a.loop else min(int(a.fade * sr), len(y) // 3)
        if n > 1:
            y[-n:] *= (np.cos(np.linspace(0, np.pi / 2, n)) ** 2)[:, None]
        secs = len(y) / sr
        lufs_in = float("-inf")
        if secs >= 0.4:
            lufs_in = pyln.Meter(sr).integrated_loudness(y)
        pk = db(np.abs(y).max())
        if not np.isfinite(lufs_in):
            mode, gain = "peak", a.short_peak - pk
        else:
            mode, gain = "lufs", a.lufs - lufs_in
            if pk + gain > a.peak:
                mode, gain = "LIMITED", a.peak - pk
        y = y * 10 ** (gain / 20)
        lufs_out = pyln.Meter(sr).integrated_loudness(y) if secs >= 0.4 else float("-inf")
        name = os.path.splitext(os.path.basename(path))[0]
        sf.write(os.path.join(a.out, name + ".wav"), y, sr, subtype="PCM_24")
        rec[name] = dict(mode=mode, lufs_in=round(lufs_in, 2), gain_db=round(gain, 2), lufs_out=round(lufs_out, 2),
                         peak_dbfs=round(db(np.abs(y).max()), 2), secs=round(secs, 3))
        r = rec[name]
        print(f"MASTER {name} mode={mode} in={r['lufs_in']} gain={r['gain_db']} out={r['lufs_out']} peak={r['peak_dbfs']} secs={r['secs']}")
    json.dump(rec, open(os.path.join(a.out, "master.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

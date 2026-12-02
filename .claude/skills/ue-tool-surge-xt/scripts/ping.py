#!/usr/bin/env python3
"""ping.py: count bell-like "dings" in a sound or a film: a sharp onset followed by a narrow tonal peak that keeps ringing and
decays (bells, chimes, plucks, glassy pings, sine pops). Soft-attack pads, strings and drones do not count.

Players often describe a score or a movement sound full of these as "a bell ringing all the time", even when no bell patch
was used: generative music models, plucked patches and short sine blips all produce them. Run it on every music cue and
on any sound that repeats while the player moves, and on the final film.

How it decides: in 250 Hz - 8 kHz, an onset (energy up 6 dB or more, not near silence) where a narrow peak appears that is
14 dB or more above its spectral neighbourhood, 10 dB or more above its own level before the onset, still there for 150 ms
(85 % of frames) and not swelling up. A ring at 900 Hz or higher is counted again as "high": bells, chimes and pings sit
there; bass and cello notes sit lower.

  python ping.py file.wav [more.wav|film.mp4 ...] [--times]
prints:  PING <file> <count> <per-minute>  high <count> <per-minute>  [time@Hz ...]
Reading a film needs ffmpeg on PATH (soundfile reads WAV, FLAC and OGG directly)."""
import os, subprocess, sys, tempfile
import numpy as np
import soundfile as sf
from scipy import signal


def read(path):
    try:
        return sf.read(path, always_2d=True)
    except Exception:
        with tempfile.TemporaryDirectory() as d:
            w = os.path.join(d, "a.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "2", "-ar", "48000", w], check=True)
            return sf.read(w, always_2d=True)


def pings(path):
    y, sr = read(path)
    m = y.mean(axis=1)
    if np.abs(m).max() < 1e-6:
        return [], len(m) / sr
    hop = 512
    fr, t, Z = signal.stft(m, sr, nperseg=2048, noverlap=2048 - hop)
    band = (fr >= 250) & (fr <= 8000)
    B = 20 * np.log10(np.abs(Z[band]) + 1e-9)
    E = 10 * np.log10((np.abs(Z[band]) ** 2).sum(axis=0) + 1e-12)
    P = B - signal.medfilt2d(B, kernel_size=(31, 1))          # how far each bin stands above its neighbourhood
    ring = int(0.15 * sr / hop)
    out, last = [], -1e9
    floor = E.max() - 45.0
    for i in range(4, len(t) - ring):
        if E[i] < floor or E[i] - E[i - 4:i - 1].mean() < 6.0:    # an onset that is not near silence
            continue
        if t[i] - last < 0.12:
            continue
        hit = False
        for k in np.where(P[:, i + 1] > 14.0)[0]:
            lo, hi = max(k - 1, 0), k + 2
            held = (P[lo:hi, i + 1:i + 1 + ring].max(axis=0) > 14.0).mean()
            lev0 = B[lo:hi, i + 1].max()
            lev1 = B[lo:hi, i + ring].max()
            new = lev0 - B[lo:hi, i - 4:i - 1].max() >= 10.0          # the note starts here (not a pad already sounding)
            if new and held >= 0.85 and lev0 - 30.0 < lev1 <= lev0 + 1.0:   # keeps ringing, does not swell
                hit = float(fr[band][k])
                break
        if hit:
            out.append((round(float(t[i]), 2), hit))
            last = t[i]
    return out, len(m) / sr


if __name__ == "__main__":
    show = "--times" in sys.argv
    for p in [a for a in sys.argv[1:] if not a.startswith("--")]:
        ts, dur = pings(p)
        hi = [a for a, f in ts if f >= 900.0]
        mins = max(dur, 1.0) / 60.0
        extra = ("  " + " ".join("%s@%d" % (a, f) for a, f in ts[:60])) if show else ""
        print("PING %-28s %4d %6.1f/min   high %4d %6.1f/min%s" % (os.path.basename(p), len(ts), len(ts) / mins, len(hi), len(hi) / mins, extra))

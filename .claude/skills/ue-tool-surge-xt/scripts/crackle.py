"""crackle.py <media>... : crackle rate, i.e. short bursts in the 2-8 kHz band.
For each file: per second, the number of 4 ms frames whose 2-8 kHz energy jumps >= 9 dB over the median of the
surrounding 80 ms and is above -60 dBFS. Rain recordings, short noise drips and buffer glitches all show as bursts.
Prints the mean rate, the worst seconds, and (with --sec) the full per-second list."""
import subprocess, sys
import numpy as np
from scipy import signal
from scipy.ndimage import median_filter

R = 48000
full = "--sec" in sys.argv
for src in [a for a in sys.argv[1:] if not a.startswith("--")]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(R), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    m = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    b, a = signal.butter(4, [2000 / (R / 2), 8000 / (R / 2)], "band")
    h = signal.lfilter(b, a, m)
    F = int(R * 0.004)
    nf = len(h) // F
    e = (h[:nf * F].reshape(nf, F) ** 2).mean(1) + 1e-14
    db = 10 * np.log10(e)
    med = median_filter(db, size=21, mode="nearest")
    burst = (db - med >= 9) & (db > -60)
    # count a burst once (rising edge)
    on = burst & ~np.concatenate([[False], burst[:-1]])
    sec = np.zeros(int(np.ceil(nf * 0.004)) + 1)
    for i in np.nonzero(on)[0]: sec[int(i * 0.004)] += 1
    dur = len(m) / R
    worst = np.argsort(sec)[::-1][:6]
    print("CRACKLE %-60s %6.1f s  bursts %5d  rate %.2f/s  worst %s" % (src[-60:], dur, on.sum(), on.sum() / max(dur, 1e-3),
          " ".join("%d:%d" % (w, sec[w]) for w in worst)))
    if full: print("   ", " ".join("%d" % s for s in sec))

"""clicks.py <media> [--rate 48000]: find crackle in a film's sound.
Reports: runs of exact digital silence inside sound (buffer underruns), sample jumps far above the local signal
(clicks), and clipped samples. Prints per-second counts so the bad stretches show."""
import subprocess, sys
import numpy as np

src = sys.argv[1]
R = 48000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "2", "-ar", str(R), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
a = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
m = a.mean(axis=1)
n = len(m)
print("CLICKS samples %d seconds %.1f peak %.3f" % (n, n / R, np.abs(a).max()))
clip = np.abs(a).max(axis=1) >= 0.999
print("CLICKS clipped samples %d" % clip.sum())
# clicks: second difference much larger than the local (10 ms) RMS of the second difference
d2 = np.abs(np.diff(m, 2))
w = int(R * 0.01)
k = np.ones(w) / w
loc = np.sqrt(np.convolve(d2 ** 2, k, mode="same")) + 1e-5
lvl = np.sqrt(np.convolve(m[1:-1] ** 2, k, mode="same"))
spike = (d2 > 8 * loc) & (d2 > 0.02)
idx = np.nonzero(spike)[0]
# merge spikes closer than 5 ms
ev = []
for i in idx:
    if not ev or i - ev[-1][-1] > R * 0.005: ev.append([i])
    else: ev[-1].append(i)
print("CLICKS spike events %d" % len(ev))
# digital silence runs inside sound: >= 2 ms of exact zeros (or exact repeats) with sound on both sides
z = np.abs(np.diff(m)) < 1e-7
runs = []
i = 0
zz = np.nonzero(z)[0]
if len(zz):
    st = zz[0]; pr = zz[0]
    for j in zz[1:]:
        if j != pr + 1:
            runs.append((st, pr)); st = j
        pr = j
    runs.append((st, pr))
holes = []
for st, en in runs:
    L = en - st + 1
    if L < R * 0.002: continue
    before = np.abs(m[max(0, st - 480):st]).max() if st > 0 else 0
    after = np.abs(m[en + 1:en + 481]).max() if en + 1 < n else 0
    if before > 0.01 and after > 0.01: holes.append((st, L))
print("CLICKS dropouts (flat runs >= 2 ms between sound) %d" % len(holes))
for st, L in holes[:40]: print("  hole t=%.3f len=%.1f ms" % (st / R, L * 1000 / R))
per = {}
for e in ev: per[int(e[0] / R)] = per.get(int(e[0] / R), 0) + 1
print("CLICKS spikes per second:", " ".join("%d:%d" % (s, c) for s, c in sorted(per.items())))
for e in ev[:40]:
    i = e[0]
    print("  spike t=%.4f jump %.3f local %.4f level %.3f" % (i / R, d2[i], loc[i], lvl[i]))

#!/usr/bin/env python3
"""An environment film's sound bed, made with Surge XT (ue-tool-surge-xt: factory patch -> VST3 state -> MIDI -> WAV) and
shaped with pedalboard filters. Timed to the film: ravine 0-8 s, bridge 8-13 s, camp 13-21 s, jungle grove 21-30 s.
Usage: python fc_audio.py <out_dir>   (env SURGE_VST, SURGE_PATCHES)
Writes one WAV + JSON per layer and fc_bed.wav (30 s, 48 kHz stereo, peak -1 dBFS)."""
import os, re, sys, json, random
import numpy as np, soundfile as sf, pedalboard

VST = os.environ["SURGE_VST"]; PATCHES = os.environ["SURGE_PATCHES"]
OUT = sys.argv[1]; SR = 48000; DUR = 30.0
A = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
os.makedirs(OUT, exist_ok=True)

def juce_b64(b):
    bits = len(b) * 8; out = []
    for i in range(0, bits, 6):
        v = 0
        for k in range(6):
            j = i + k
            if j < bits and (b[j >> 3] >> (j & 7)) & 1: v |= 1 << k
        out.append(A[v])
    return "%d.%s" % (len(b), "".join(out))
def find(name):
    for d, _, fs in os.walk(PATCHES):
        for f in fs:
            if f[:-4].lower() == name.lower(): return os.path.join(d, f)
    raise SystemExit("no patch " + name)
def render(name, notes, seconds=DUR + 4):
    p = pedalboard.load_plugin(VST)
    chunk = open(find(name), "rb").read()[60:]; assert chunk[:4] == b"sub3"
    st = p.raw_state.decode("latin1")
    p.raw_state = re.sub(r"<IComponent>[^<]*</IComponent>", "<IComponent>" + juce_b64(chunk) + "</IComponent>", st).encode("latin1")
    msgs = []
    for n, v, t, l in notes: msgs += [([0x90, n, v], t), ([0x80, n, 0], t + l)]
    p([], duration=1.0, sample_rate=SR, num_channels=2, buffer_size=512, reset=False)
    a = p(msgs, duration=seconds, sample_rate=SR, num_channels=2, buffer_size=512, reset=False).T
    return a[: int(DUR * SR)].astype(np.float32)
def env(points):
    """Piecewise-linear gain envelope over the film: [(t, gain), ...]."""
    t = np.arange(int(DUR * SR)) / SR; ts, gs = zip(*points)
    return np.interp(t, ts, gs)[:, None].astype(np.float32)
def norm(a, rms_db):
    a = a - a.mean(0); r = np.sqrt((a ** 2).mean()) + 1e-9
    return a * (10 ** (rms_db / 20) / r)

layers = {}
# wind: a noise patch, swept low-pass in slices (gusts), soft
w = render("Radio Noise", [(48, 100, 0.0, 29.8)])
lo = pedalboard.Pedalboard([pedalboard.LowpassFilter(cutoff_frequency_hz=320), pedalboard.HighpassFilter(cutoff_frequency_hz=80)])(w.T, SR).T
hi = pedalboard.Pedalboard([pedalboard.LowpassFilter(cutoff_frequency_hz=1100), pedalboard.HighpassFilter(cutoff_frequency_hz=150)])(w.T, SR).T
tt = np.arange(len(w))[:, None] / SR
g = (0.5 + 0.5 * np.sin(tt * 0.62 + 1.3)) * (0.6 + 0.4 * np.sin(tt * 1.7 + 0.4) ** 2)   # slow gusts, no steps
gust = (lo * (1 - g) + hi * g * 0.8).astype(np.float32)
gust = pedalboard.Pedalboard([pedalboard.Reverb(room_size=0.8, wet_level=0.35, dry_level=0.7)])(gust.T, SR).T.astype(np.float32)
layers["fc_wind"] = ("Radio Noise + swept low-pass", [(48, 100, 0.0, 29.8)], norm(gust, -24) * env([(0, 0), (1.5, 1), (12, 1), (16, 0.6), (21, 0.5), (25, 0.35), (30, 0.3)]))
# cold pad: E minor add9, low
pad = render("Still", [(40, 70, 0.0, 29.6), (47, 62, 0.2, 29.4), (54, 55, 0.4, 29.2), (59, 48, 6.0, 23.5)])
layers["fc_pad"] = ("Still", "E2 B2 F#3 B3", norm(pad, -26) * env([(0, 0), (2.5, 1), (17, 1), (21, 0.8), (30, 0.9)]))
# icy plucks as the snow falls
rr = random.Random(11); pent = [76, 79, 81, 83, 86, 88]; plucks = []; t = 1.2
while t < 28.5:
    plucks.append((rr.choice(pent), rr.randint(45, 75), round(t, 2), 0.35)); t += rr.choice((0.9, 1.3, 1.7))
ice = render("Icebreaker", plucks)
ice = pedalboard.Pedalboard([pedalboard.Reverb(room_size=0.9, wet_level=0.45, dry_level=0.55)])(ice.T, SR).T.astype(np.float32)
layers["fc_ice"] = ("Icebreaker", plucks, norm(ice, -31))
# fire crackle at the camp (camera reaches the camp from ~12 s)
fire = render("Crackling", [(60, 90, 9.0, 16.0)])
fire = pedalboard.Pedalboard([pedalboard.LowpassFilter(cutoff_frequency_hz=5200)])(fire.T, SR).T.astype(np.float32)
layers["fc_fire"] = ("Crackling", [(60, 90, 9.0, 16.0)], norm(fire, -30) * env([(0, 0), (10.5, 0), (14, 1), (20.5, 1), (24, 0), (30, 0)]))
# reveal: a soft bell chord on the wide camp shot
bell = render("Fantasy Bell", [(64, 70, 16.2, 3.2), (71, 62, 16.25, 3.2), (78, 55, 16.3, 3.2), (59, 52, 26.8, 2.8), (66, 46, 26.85, 2.8), (71, 42, 26.9, 2.8)])
layers["fc_bell"] = ("Fantasy Bell", "E4 B4 F#5 at 16.2 s; B3 F#4 B4 at 26.8 s", norm(bell, -29))

log = {}
mix = np.zeros((int(DUR * SR), 2), np.float32)
for k, (patch, notes, a) in layers.items():
    sf.write(os.path.join(OUT, k + ".wav"), a, SR, subtype="PCM_24")
    json.dump({"patch": patch, "notes": notes, "tool": "Surge XT (factory patch) via pedalboard"}, open(os.path.join(OUT, k + ".json"), "w"), indent=1, default=str)
    mix += a; log[k] = patch
n = len(mix); fi, fo = int(0.4 * SR), int(1.5 * SR)
mix[:fi] *= np.linspace(0, 1, fi)[:, None]; mix[n - fo:] *= np.linspace(1, 0, fo)[:, None]
mix = np.tanh(mix * 1.1) / 1.1
mix *= 10 ** (-1 / 20) / max(1e-9, np.abs(mix).max())
sf.write(os.path.join(OUT, "fc_bed.wav"), mix, SR, subtype="PCM_24")
print("AUDIO done", log)

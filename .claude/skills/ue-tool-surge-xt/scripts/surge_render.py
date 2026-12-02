#!/usr/bin/env python3
"""surge_render.py: Surge XT (GPL-3.0; output is ours) rendered offline through pedalboard (GPL-3.0). A factory patch (.fxp) is put
into the plugin's VST3 state (its chunk is the same 'sub3' patch data), MIDI notes are played, the audio is written to WAV.
Example jobs: relay power-up, zap, UI select, drone hum, skim, impact, alarm -> out/<name>.wav.
Edit JOBS for your game. Env: TOOLS_DIR, SURGE_VST, SURGE_PATCHES. Run each render through crackle.py (references/walkthrough.md)."""
import os, re, sys, json
import numpy as np, soundfile as sf, pedalboard

TL = os.environ.get("TOOLS_DIR", os.path.expanduser("~/ue-tools"))
VST = os.environ.get("SURGE_VST", TL + "/tools/surge/usr/lib/vst3/Surge XT.vst3")
PATCHES = os.environ.get("SURGE_PATCHES", TL + "/tools/surge/usr/share/surge-xt/patches_factory")
OUT = "out"; SR = 48000
A = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
os.makedirs(OUT, exist_ok=True)


def juce_b64(b):
    """JUCE MemoryBlock::toBase64Encoding: '<size>.<6-bit little-endian groups>'"""
    bits = len(b) * 8; out = []
    for i in range(0, bits, 6):
        v = 0
        for k in range(6):
            j = i + k
            if j < bits and (b[j >> 3] >> (j & 7)) & 1:
                v |= 1 << k
        out.append(A[v])
    return "%d.%s" % (len(b), "".join(out))


def load_patch(p, path):
    fxp = open(path, "rb").read()
    chunk = fxp[60:]
    assert chunk[:4] == b"sub3", path
    st = p.raw_state.decode("latin1")
    st = re.sub(r"<IComponent>[^<]*</IComponent>", "<IComponent>" + juce_b64(chunk) + "</IComponent>", st)
    p.raw_state = st.encode("latin1")


def render(p, notes, seconds):
    """notes: [(midi note, velocity, start s, length s)]"""
    msgs = []
    for n, v, t, l in notes:
        msgs.append(([0x90, n, v], t)); msgs.append(([0x80, n, 0], t + l))
    # Surge swaps a patch in on its audio thread: play silence first so the new patch is in before the notes
    p([], duration=1.0, sample_rate=SR, num_channels=2, buffer_size=512, reset=False)
    audio = p(msgs, duration=seconds, sample_rate=SR, num_channels=2, buffer_size=512, reset=False)
    return audio.T


def find(name):
    for d, _, fs in os.walk(PATCHES):
        for f in fs:
            if f[:-4].lower() == name.lower():
                return os.path.join(d, f)
    raise SystemExit("no patch " + name)


p = pedalboard.load_plugin(VST)
JOBS = [  # (output name, factory patch, notes, seconds)
    ("surge_relay_powerup", "Space Cadet", [(48, 110, 0.0, 1.6)], 3.0),
    ("surge_zap", "Damage Dealer", [(72, 127, 0.0, 0.3)], 1.5),
    ("surge_ui_select", "Metal Pluck", [(84, 100, 0.0, 0.08)], 0.8),
    ("surge_drone_hum", "Unsettler", [(36, 90, 0.0, 6.0)], 7.0),
    ("surge_skim", "Aliens", [(76, 110, 0.0, 0.35)], 1.0),
    ("surge_impact", "Kick 909ish", [(36, 127, 0.0, 0.2)], 1.0),
    ("surge_alarm", "Alarm", [(64, 110, 0.0, 1.5)], 2.5),
]
# the factory folder to fall back to when a job's patch is missing: one entry per job, kept beside JOBS
FALLBACK = {"surge_relay_powerup": "FX", "surge_zap": "FX", "surge_ui_select": "Plucks", "surge_drone_hum": "Pads",
            "surge_skim": "FX", "surge_impact": "Percussion", "surge_alarm": "FX"}
nofb = [j[0] for j in JOBS if j[0] not in FALLBACK]
if nofb:
    raise SystemExit("SURGE_PROBLEM no FALLBACK category for " + ", ".join(nofb) + ": add one beside JOBS")
listing = {}
for d, _, fs in os.walk(PATCHES):
    for f in fs:
        listing.setdefault(os.path.basename(d), []).append(f[:-4])
json.dump(listing, open(os.path.join(OUT, "factory_patches.json"), "w"), indent=1)
done = []
for name, patch, notes, secs in JOBS:
    try:
        path = find(patch)
    except SystemExit:
        # fall back to the first patch in the category that best matches the sound's job
        cat = FALLBACK[name]
        if not listing.get(cat):
            raise SystemExit("SURGE_PROBLEM no patch %s and no factory folder %s to fall back to (in %s)" % (patch, cat, PATCHES))
        path = os.path.join(PATCHES, cat, sorted(listing[cat])[0] + ".fxp")
    load_patch(p, path)
    a = render(p, notes, secs)
    peak = float(np.abs(a).max())
    sf.write(os.path.join(OUT, name + ".wav"), a, SR, subtype="PCM_24")
    done.append((name, os.path.relpath(path, PATCHES), round(peak, 3)))
    print("SURGE", name, "patch=" + os.path.relpath(path, PATCHES), "peak=%.3f" % peak, "rms=%.4f" % float(np.sqrt((a ** 2).mean())), flush=True)
json.dump(done, open(os.path.join(OUT, "renders.json"), "w"), indent=1)

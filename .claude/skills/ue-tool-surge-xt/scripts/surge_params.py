#!/usr/bin/env python3
"""surge_params.py: build a Surge XT sound from an Init template by setting parameters by name, instead of loading a finished
factory patch. Every parameter set is written to a JSON beside the WAV, so the sound can be remade exactly.

  python surge_params.py --list [regex]      every parameter (about 600) with its current value, e.g. --list "a_(osc_1|filter_1|amp_eg)"
  python surge_params.py                     renders the example JOBS below to out/<name>.wav + out/<name>.json

Parameter names come from the plugin: scene A is a_..., e.g. a_osc_1_type, a_filter_1_cutoff, a_amp_eg_attack, a_noise_mute.
Many parameters only take values from a list of strings ('LP 12 dB', '3 voices', '812.5 ms'). set_param() accepts the exact
string, or a number in ms or Hz, which it maps to the nearest listed value (attack 900 -> '902.5 ms', release 1600 ->
'1.59 s'). Read back what was set in the JSON. Env: TOOLS_DIR, SURGE_VST, SURGE_PATCHES. Check every render with crackle.py, then level it with master.py."""
import json, os, re, sys
import numpy as np, soundfile as sf, pedalboard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TL = os.environ.get("TOOLS_DIR", os.path.expanduser("~/ue-tools"))
VST = os.environ.get("SURGE_VST", TL + "/tools/surge/usr/lib/vst3/Surge XT.vst3")
PATCHES = os.environ.get("SURGE_PATCHES", TL + "/tools/surge/usr/share/surge-xt/patches_factory")
OUT = "out"; SR = 48000
A = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"


def juce_b64(b):
    bits = len(b) * 8; out = []
    for i in range(0, bits, 6):
        v = 0
        for k in range(6):
            j = i + k
            if j < bits and (b[j >> 3] >> (j & 7)) & 1:
                v |= 1 << k
        out.append(A[v])
    return "%d.%s" % (len(b), "".join(out))


def load_template(p, name="Init Sine"):
    """Templates/<name>.fxp: Init Sine, Init Saw, Init Square, Init FM2, Init Wavetable, Init Modern, ..."""
    fxp = open(os.path.join(PATCHES, "Templates", name + ".fxp"), "rb").read()
    assert fxp[60:64] == b"sub3", name
    st = p.raw_state.decode("latin1")
    st = re.sub(r"<IComponent>[^<]*</IComponent>", "<IComponent>" + juce_b64(fxp[60:]) + "</IComponent>", st)
    p.raw_state = st.encode("latin1")
    p([], duration=1.0, sample_rate=SR, num_channels=2, buffer_size=512, reset=False)   # let the patch swap in


UNIT = {"ms": 1.0, "s": 1000.0, "hz": 1.0, "khz": 1000.0}    # numbers given to set_param are in ms and Hz


def _num(s):
    m = re.match(r"\s*(-?[\d.]+)\s*([a-zA-Z]*)", str(s))
    if not m:
        return None
    return float(m.group(1)) * UNIT.get(m.group(2).lower(), 1.0)


def set_param(p, name, value):
    if name not in p.parameters:
        near = [k for k in p.parameters if name.split("_")[-1] in k][:12]
        raise SystemExit(f"no parameter {name}; similar: {near}")
    q = p.parameters[name]
    vals = list(q.valid_values) if getattr(q, "valid_values", None) else None
    if vals and isinstance(vals[0], str) and not isinstance(value, str):
        nums = [(_num(v), v) for v in vals if _num(v) is not None]
        if not nums:
            raise SystemExit(f"{name} takes one of {vals[:12]}...")
        value = min(nums, key=lambda t: abs(t[0] - float(value)))[1]
    elif vals and isinstance(value, str) and value not in vals:
        raise SystemExit(f"{name}: '{value}' is not allowed; it takes {vals[:16]}...")
    setattr(p, name, value)
    return q.string_value


def render(p, notes, seconds):
    msgs = []
    for n, v, t, l in notes:
        msgs.append(([0x90, n, v], t)); msgs.append(([0x80, n, 0], t + l))
    return p(msgs, duration=seconds, sample_rate=SR, num_channels=2, buffer_size=512, reset=False).T


# (name, template, {parameter: value}, notes (midi, velocity, start s, length s), seconds)
JOBS = [
    ("soft_pad", "Init Saw", {
        "a_osc_1_unison_voices": "3 voices", "a_osc_1_unison_detune": 12,
        "a_filter_1_type": "LP 12 dB", "a_filter_1_cutoff": 1400.0, "a_filter_1_resonance": 10,
        "a_amp_eg_attack": 900, "a_amp_eg_release": 1600, "a_noise_mute": True,
     }, [(50, 90, 0.0, 4.0), (57, 80, 0.0, 4.0), (62, 80, 0.0, 4.0), (66, 75, 0.0, 4.0)], 7.0),
    ("ui_tick", "Init Sine", {
        "a_amp_eg_attack": 0, "a_amp_eg_decay": 60, "a_amp_eg_sustain": 0, "a_amp_eg_release": 40,
     }, [(84, 100, 0.0, 0.05)], 0.4),
]

if __name__ == "__main__":
    p = pedalboard.load_plugin(VST)
    if "--list" in sys.argv:
        rx = re.compile(sys.argv[sys.argv.index("--list") + 1] if len(sys.argv) > sys.argv.index("--list") + 1 else ".")
        for k, q in p.parameters.items():
            if rx.search(k):
                print(f"{k:42s} {q.string_value}")
        sys.exit(0)
    os.makedirs(OUT, exist_ok=True)
    for name, tmpl, params, notes, secs in JOBS:
        load_template(p, tmpl)
        got = {k: set_param(p, k, v) for k, v in params.items()}
        a = render(p, notes, secs)
        sf.write(os.path.join(OUT, name + ".wav"), a, SR, subtype="PCM_24")
        json.dump({"template": tmpl, "parameters": got, "notes": notes, "seconds": secs}, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
        print("SURGE", name, "template=" + tmpl, "peak=%.3f" % float(np.abs(a).max()), "rms=%.4f" % float(np.sqrt((a ** 2).mean())),
              " ".join(f"{k}={v!r}" for k, v in got.items()), flush=True)

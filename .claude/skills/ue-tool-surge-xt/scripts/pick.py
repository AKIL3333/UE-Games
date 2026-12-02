"""pick.py: renders candidate Surge XT factory patches with one note and prints each one's crackle bursts, peak and RMS, so only
clean patches are listened to. Edit the patch list and the note. Uses surge_render.py and crackle.py from this folder."""
import sys, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "surge_render.py")).read().split("p = pedalboard.load_plugin(VST)")[0]
ns = {}; exec(src, ns)
import pedalboard, soundfile as sf, numpy as np
p = pedalboard.load_plugin(ns["VST"])
os.makedirs("cand", exist_ok=True)
for name in ("Space Adventure 1", "Space Adventure 2", "Space Cadet", "Rather Low", "Fireworks", "Harm", "Spooky Fish"):
    path = ns["find"](name); ns["load_patch"](p, path)
    a = ns["render"](p, [(48, 110, 0.0, 1.6)], 3.0)
    f = "cand/%s.wav" % name.replace(" ", "_"); sf.write(f, a, 48000, subtype="PCM_24")
    r = subprocess.run([sys.executable, os.path.join(HERE, "crackle.py"), f], capture_output=True, text=True).stdout.strip().splitlines()[-1]
    b = r.split("bursts")[1].split()[0]
    print("CAND %-18s bursts %s peak %.2f rms %.4f" % (name, b, float(np.abs(a).max()), float(np.sqrt((a**2).mean()))))

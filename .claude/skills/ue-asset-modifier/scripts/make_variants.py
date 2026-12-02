"""make_variants.py: one source model -> a family of game-ready variants from a recipe list, plus a preview page.

  python make_variants.py recipes.json OUT_DIR [--blender blender] [--preview] [--gpu]

recipes.json:
  {"in": "RawAssets/khronos/Lantern.glb",
   "common": ["--height", "2.6"],                      # options given to every variant (optional)
   "variants": {"mossy": ["--weather", "moss", "--ao"],
                "rusted_teal": ["--hue", "160", "--weather", "grime"],
                "voxel": ["--voxel", "40"]}}
Each variant runs restyle_asset.py (options as in its docstring) and writes OUT_DIR/<variant>.glb plus its PNG maps.
--preview renders OUT_DIR/preview/f_0001.jpg: the original beside every variant, with look_preview.py.
Prints VARIANTS_DONE <ok>/<total>."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
rec, out = json.load(open(args[0])), os.path.abspath(args[1])
blender = args[args.index("--blender") + 1] if "--blender" in args else "blender"
os.makedirs(out, exist_ok=True)
src = os.path.abspath(rec["in"])
ok, made = 0, []
for name, opts in rec["variants"].items():
    dst = os.path.join(out, name + ".glb")
    cmd = [blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "restyle_asset.py"), "--", "--in", src, "--out", dst]
    cmd += rec.get("common", []) + opts + (["--gpu"] if "--gpu" in args else [])
    with open(os.path.join(out, name + ".log"), "w") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    line = next((l for l in open(os.path.join(out, name + ".log")) if l.startswith("RESTYLE_OK")), None)
    print(name, line.strip() if line else "FAILED (see %s.log)" % name, flush=True)
    if line:
        ok += 1; made.append((name, dst))
if "--preview" in args and made:
    items = [dict(file=src, label="original", src=os.path.basename(src))] + \
            [dict(file=p, label=n, src="variant") for n, p in made]
    spec = os.path.join(out, "preview.json")
    json.dump(dict(title="variants", layout="grid", cols=4, frames=1, samples=24, items=items), open(spec, "w"))
    subprocess.run([blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "look_preview.py"), "--", spec,
                    os.path.join(out, "preview")], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    print("PREVIEW", os.path.join(out, "preview", "f_0001.jpg"))
print("VARIANTS_DONE %d/%d" % (ok, len(rec["variants"])))

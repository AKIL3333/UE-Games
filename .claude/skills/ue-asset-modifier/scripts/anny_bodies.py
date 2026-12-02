"""anny_bodies.py: a cast of different human bodies (newborn to old, slim to heavy, short to tall) from Anny
(NAVER LABS; Apache-2.0 code on CC0 MakeHuman data), as OBJ files with UVs in metres, Z-up, feet at 0.
Uses the default "anny" topology only: the "smplx" topology downloads non-commercial data, and this script refuses it.

  pip install torch numpy  and  pip install git+https://github.com/naver/anny   (Python 3.10; see SKILL.md)
  python anny_bodies.py OUT_DIR

Edit SETS to the cast you need. Phenotype values are 0-1; age anchors: -1/3 newborn, 0 baby, 1/3 child,
2/3 young adult, 1 old; gender 0 male, 1 female. The bodies are bare base meshes: dress, texture and rig them
(ue-characters-and-assets, ue-tool-rigify) before use."""
import json, os, sys
import numpy as np, torch, anny
import anny.paths as ap

def _refuse(*a, **k):
    raise SystemExit("refusing to download Anny's non-commercial data")
ap.download_noncommercial_data = _refuse

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
try:
    model = anny.Anny(phenotypes="all").to(dtype=torch.float32)
except TypeError:
    model = anny.Anny().to(dtype=torch.float32)
print("ANNY phenotypes", list(model.phenotype_labels))
pose = torch.eye(4)[None, None].repeat(1, model.bone_count, 1, 1)
faces = np.asarray(model.faces)
uv = model.texture_coordinates.cpu().numpy()
fuv = model.face_texture_coordinate_indices.cpu().numpy()

# Anny anchors: age -1/3 newborn, 0 baby, 1/3 child, 2/3 young adult, 1 old; gender 0 male, 1 female
F, M, AD = 0.95, 0.05, 0.667
SETS = {
    "ages": [
        ("baby_f", dict(age=0.02, gender=F)), ("child4_m", dict(age=0.17, gender=M)), ("child8_f", dict(age=0.3, gender=F)),
        ("teen_m", dict(age=0.5, gender=M)), ("adult_f", dict(age=AD, gender=F)), ("adult_m", dict(age=AD, gender=M)),
        ("middle_f", dict(age=0.82, gender=F, weight=0.6)), ("elder_m", dict(age=0.95, gender=M, weight=0.45, muscle=0.3)),
        ("elder_f", dict(age=1.0, gender=F, weight=0.55, muscle=0.25)),
    ],
    "builds": [
        ("slim_tall_f", dict(age=AD, gender=F, weight=0.15, height=0.6, muscle=0.4)),
        ("athlete_f", dict(age=AD, gender=F, weight=0.45, muscle=1.0, height=0.4)),
        ("heavy_f", dict(age=AD, gender=F, weight=1.0, muscle=0.4, height=0.25)),
        ("short_round_m", dict(age=AD, gender=M, weight=0.9, height=0.1, muscle=0.4, proportions=0.2)),
        ("strongman_m", dict(age=AD, gender=M, weight=0.8, muscle=1.0, height=0.45)),
        ("wiry_m", dict(age=AD, gender=M, weight=0.0, muscle=0.6, height=0.3)),
        ("lanky_m", dict(age=AD, gender=M, weight=0.2, height=0.6, proportions=1.0)),
        ("androgynous", dict(age=AD, gender=0.5, weight=0.4, muscle=0.5, height=0.3)),
    ],
}
report = {}
for set_name, people in SETS.items():
    for name, ph in people:
        kw = {k: 0.5 for k in model.phenotype_labels}
        kw.update({k: v for k, v in ph.items() if k in kw})
        with torch.no_grad():
            out = model(pose_parameters=pose, phenotype_kwargs=kw)
        v = out["vertices"].squeeze(0).cpu().numpy()
        # Anny is Z-up in metres
        v[:, 2] -= v[:, 2].min()
        v[:, 0] -= v[:, 0].mean(); v[:, 1] -= v[:, 1].mean()
        h = float(v[:, 2].max())
        p = os.path.join(OUT, f"{set_name}__{name}.obj")
        with open(p, "w") as f:
            f.write("# Anny (Apache-2.0; MakeHuman CC0 assets) %s %s\n" % (name, json.dumps(kw)))
            for a in v:
                f.write("v %.5f %.5f %.5f\n" % tuple(a))
            for t in uv:
                f.write("vt %.5f %.5f\n" % (t[0], t[1]))
            for fi, ti in zip(faces, fuv):
                f.write("f " + " ".join("%d/%d" % (a + 1, b + 1) for a, b in zip(fi, ti)) + "\n")
        report[f"{set_name}__{name}"] = dict(height_m=round(h, 3), phenotype=kw)
        print("ANNY", set_name, name, "height %.2f m" % h, "verts", len(v), "faces", len(faces), flush=True)
json.dump(report, open(os.path.join(OUT, "anny_report.json"), "w"), indent=1)
print("ANNY_DONE", len(report))

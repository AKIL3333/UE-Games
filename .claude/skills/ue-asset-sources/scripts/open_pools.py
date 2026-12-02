"""open_pools.py: list and fetch from the open pools that need no account. Standard library only, except the
smithsonian and objaverse commands, which read parquet indexes (pip install pyarrow).

  python open_pools.py gso list [--grep WORD]            Google Scanned Objects (CC BY 4.0), 1,033 names
  python open_pools.py gso get NAME OUT_DIR              -> OUT_DIR/NAME/meshes/model.obj (+ texture.png beside it)
  python open_pools.py thingi list [--grep WORD]         Thingi10K things under usable licences (CC BY, CC0, PD, BSD)
  python open_pools.py thingi get THING_ID OUT_DIR       -> OUT_DIR/<thing id>/: the largest file of that thing (STL, mm)
  python open_pools.py khronos list [--objects]          Khronos glTF samples with usable licences (--objects: real
                                                         objects only, not test shapes)
  python open_pools.py khronos get NAME OUT_DIR          -> OUT_DIR/NAME/NAME.glb
  python open_pools.py smithsonian list [--grep WORD]    Smithsonian Open Access 3D (CC0), via the Objaverse-XL index
  python open_pools.py smithsonian get INDEX OUT_DIR     -> OUT_DIR/<title>/<title>.glb by its row number in the list
  python open_pools.py objaverse lookup UID              licence of one Objaverse (Sketchfab) object in the index;
                                                         re-check it live on Sketchfab before use (licences change)

Every 'get' writes CREDITS.txt (name, author, licence, source URL) beside the file. Brands and other people's
characters still have to be refused by eye: the names in these pools carry brand names freely."""
import csv, io, json, os, re, shutil, sys, urllib.error, urllib.request, zipfile

UA = {"User-Agent": "asset-fetch/1.0"}
CACHE = os.environ.get("OPEN_POOLS_CACHE", os.path.expanduser("~/.cache/open_pools"))
HF = "https://huggingface.co/datasets"


def fetch(url, path=None):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=600) as r:
        data = r.read()
    if path:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        open(path, "wb").write(data)
    return data


def cached(name, url):
    p = os.path.join(CACHE, name)
    if not os.path.exists(p):
        print("downloading index", name, file=sys.stderr)
        fetch(url, p)
    return p


def grep_ok(text, args):
    if "--grep" not in args:
        return True
    return args[args.index("--grep") + 1].lower() in text.lower()


def credits(d, name, author, lic, url):
    open(os.path.join(d, "CREDITS.txt"), "a").write("%s | %s | %s | %s\n" % (name, author, lic, url))


# ---------------------------------------------------------------- Google Scanned Objects (Gazebo Fuel, owner GoogleResearch)
FUEL = "https://fuel.gazebosim.org/1.0/GoogleResearch/models"


def gso(args):
    if args[0] == "list":
        p = os.path.join(CACHE, "gso.json")
        if not os.path.exists(p):
            names, page = [], 1
            while True:
                try:
                    d = json.loads(fetch("%s?per_page=100&page=%d" % (FUEL, page)))
                except urllib.error.HTTPError:          # past the last page
                    d = []
                if not d:
                    break
                names += [[x["name"], x["license_name"]] for x in d]; page += 1
            os.makedirs(CACHE, exist_ok=True); json.dump(names, open(p, "w"))
        for n, lic in json.load(open(p)):
            if grep_ok(n, args):
                print(n, "|", lic)
    else:
        name, out = args[1], args[2]
        d = os.path.join(out, name); z = io.BytesIO(fetch("%s/%s/1/%s.zip" % (FUEL, name, name)))
        zipfile.ZipFile(z).extractall(d)
        tex = os.path.join(d, "materials", "textures", "texture.png")
        if os.path.exists(tex):                  # model.mtl names texture.png beside the OBJ
            shutil.copy(tex, os.path.join(d, "meshes", "texture.png"))
        credits(d, name, "Google LLC (Google Scanned Objects)", "CC BY 4.0", "https://app.gazebosim.org/GoogleResearch/fuel/models/" + name)
        print("GOT", os.path.join(d, "meshes", "model.obj"), "(Z-up OBJ)")


# ---------------------------------------------------------------- Thingi10K (Hugging Face mirror of 10,000 Thingiverse files)
T10 = HF + "/Thingi10K/Thingi10K/resolve/main/"
USABLE = {"Creative Commons - Attribution": "CC BY", "Creative Commons - Public Domain Dedication": "CC0",
          "Public Domain": "Public domain", "BSD License": "BSD"}


def thingi(args):
    ctx = {r["Thing ID"]: r for r in csv.DictReader(open(cached("t10k_context.csv", T10 + "metadata/contextual_data.csv"), encoding="utf-8"))}
    if args[0] == "list":
        for t, r in ctx.items():
            if r["License"] in USABLE and grep_ok(r["Name"] + " " + r["Category"], args):
                print(t, "|", USABLE[r["License"]], "|", r["Category"], "|", r["Name"].strip().replace("&#039;", "'"), "|", r["Author"])
        return
    t, out = args[1], args[2]
    r = ctx[t]
    if r["License"] not in USABLE:
        raise SystemExit("REFUSED %s: licence %s" % (t, r["License"]))
    files = [x["ID"] for x in csv.DictReader(open(cached("t10k_files.csv", T10 + "metadata/input_summary.csv"), encoding="utf-8")) if x["Thing ID"] == t]
    faces = {}
    for x in csv.DictReader(open(cached("t10k_geometry.csv", T10 + "metadata/geometry_data.csv"), encoding="utf-8")):
        if x["file_id"] in files:
            faces[x["file_id"]] = int(x["num_faces"] or 0)
    best = max(files, key=lambda f: faces.get(f, 0))
    d = os.path.join(out, t)
    p = os.path.join(d, "%s_%s.stl" % (t, best))
    fetch(T10 + "raw_meshes/%s.stl" % best, p)
    credits(d, r["Name"].strip(), r["Author"], USABLE[r["License"]], "https://www.thingiverse.com/thing:" + t)
    print("GOT", p, "| %d file(s) in this thing; this is the largest | STL in millimetres" % len(files))


# ---------------------------------------------------------------- Khronos glTF Sample Assets
KH = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/"


def khronos_meta():
    p = os.path.join(CACHE, "khronos.json")
    if not os.path.exists(p):
        out = []
        for m in json.loads(fetch(KH + "model-index.json")):
            try:
                md = json.loads(fetch(KH + m["name"] + "/metadata.json"))
            except Exception:
                continue
            lic = sorted({l.get("license", "?") for l in md.get("legal", [])})
            out.append(dict(name=m["name"], tags=m.get("tags", []), licence=lic, glb="glTF-Binary" in m["variants"],
                            authors=sorted({l.get("artist", "") or l.get("owner", "") for l in md.get("legal", [])})))
        os.makedirs(CACHE, exist_ok=True); json.dump(out, open(p, "w"))
    return json.load(open(p))


OBJECTS = {"ABeautifulGame", "AnisotropyBarnLamp", "Avocado", "BarramundiFish", "BoomBox", "ChairDamaskPurplegold",
           "CommercialRefrigerator", "Corset", "DiffuseTransmissionPlant", "DiffuseTransmissionTeacup", "FlightHelmet", "Fox",
           "GlamVelvetSofa", "GlassBrokenWindow", "GlassVaseFlowers", "IridescenceAbalone", "IridescenceLamp",
           "IridescentDishWithOlives", "Lantern", "MaterialsVariantsShoe", "MosquitoInAmber", "ScatterAnemone", "ScatterPlant",
           "SciFiHelmet", "SheenChair", "SheenWoodLeatherSofa", "SpecularSilkPouf", "StainedGlassLamp", "Suzanne", "ToyCar",
           "TrafficCone", "WaterBottle", "CarbonFibre", "USDShaderBallForGltf"}


def kh_ok(m):
    """Open licence only (no trademark, NC, Poser, SCEA or CRYENGINE terms), and not a test model."""
    return bool(m["licence"]) and all(l in ("CC0-1.0", "CC-BY-4.0") for l in m["licence"]) and "Test" not in m["name"]


def khronos(args):
    meta = {m["name"]: m for m in khronos_meta()}
    if args[0] == "list":
        for m in meta.values():
            if kh_ok(m) and ("--objects" not in args or m["name"] in OBJECTS):
                print(m["name"], "|", "/".join(m["licence"]), "|", ",".join(m["tags"]), "|", "glb" if m["glb"] else "gltf only")
        return
    name, out = args[1], args[2]
    m = meta[name]
    if not all(l in ("CC0-1.0", "CC-BY-4.0") for l in m["licence"]):
        raise SystemExit("REFUSED %s: licence %s" % (name, m["licence"]))
    d = os.path.join(out, name)
    p = os.path.join(d, name + ".glb")
    fetch(KH + "%s/glTF-Binary/%s.glb" % (name, name), p)
    credits(d, name, "; ".join(a for a in m["authors"] if a), "/".join(m["licence"]), "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/" + name)
    print("GOT", p)


# ---------------------------------------------------------------- Smithsonian (CC0) and Objaverse (Sketchfab) via Objaverse-XL
def parquet(name, url, cols):
    import pyarrow.parquet as pq
    return pq.read_table(cached(name, url), columns=cols).to_pylist()


def smithsonian(args):
    rows = parquet("xl_smithsonian.parquet", HF + "/allenai/objaverse-xl/resolve/main/smithsonian/smithsonian.parquet",
                   ["fileIdentifier", "license", "metadata"])
    if args[0] == "list":
        for i, r in enumerate(rows):
            title = json.loads(r["metadata"] or "{}").get("title", "")
            if grep_ok(title, args):
                print(i, "|", r["license"], "|", title)
        return
    r = rows[int(args[1])]; out = args[2]
    lic = str(r["license"]).lower().replace("-", "").replace(" ", "")   # the index says "Creative Commons Zero v1.0 Universal"
    if "cc0" not in lic and "creativecommonszero" not in lic:
        raise SystemExit("REFUSED row %s: licence %s" % (args[1], r["license"]))
    title = json.loads(r["metadata"] or "{}").get("title", "smithsonian_%s" % args[1])
    safe = re.sub(r"[^A-Za-z0-9]+", "_", title)[:40].strip("_")
    d = os.path.join(out, safe)
    p = os.path.join(d, safe + ".glb")
    fetch(r["fileIdentifier"], p)
    credits(d, title, "Smithsonian Institution", "CC0", r["fileIdentifier"])
    print("GOT", p)


def objaverse(args):
    uid = args[1]
    rows = parquet("xl_sketchfab.parquet", HF + "/allenai/objaverse-xl/resolve/main/sketchfab/sketchfab.parquet",
                   ["fileIdentifier", "license"])
    hit = [r for r in rows if r["fileIdentifier"].rstrip("/").endswith(uid)]
    print(hit[0] if hit else "not in the index", "| re-check live: https://sketchfab.com/3d-models/" + uid)


if __name__ == "__main__":
    pool, rest = sys.argv[1], sys.argv[2:]
    {"gso": gso, "thingi": thingi, "khronos": khronos, "smithsonian": smithsonian, "objaverse": objaverse}[pool](rest)

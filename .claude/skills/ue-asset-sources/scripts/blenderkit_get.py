"""blenderkit_get.py: search BlenderKit's free CC0 models and download one, with no account.

  python blenderkit_get.py search WORDS...            free CC0 models matching the words (one page)
  python blenderkit_get.py get ASSET_BASE_ID OUT_DIR  -> OUT_DIR/<name>/model.glb (or .gltf/.blend) + asset.json + CREDITS.txt

CC0 on BlenderKit is the uploader's claim. Refuse brands and other people's IP by eye: vehicle makes, robot makers,
film and game characters and creatures. Files come from a CDN that rejects Python's urllib, so curl downloads them."""
import json, os, re, subprocess, sys, urllib.parse, urllib.request, uuid

API = "https://www.blenderkit.com/api/v1/search/"


def search(words, extra=""):
    q = "%s+asset_type:model+license:cc_zero+is_free:true%s" % (urllib.parse.quote(words), extra)
    req = urllib.request.Request(API + "?query=" + q, headers={"User-Agent": "asset-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read()).get("results", [])


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "search":
        for r in search(" ".join(args)):
            fmts = sorted({f.get("fileType") for f in r.get("files", [])})
            print(r.get("assetBaseId"), "|", r.get("license"), "|", r.get("name"), "|", (r.get("author") or {}).get("fullName"), "|", ",".join(f for f in fmts if f))
        return
    base, out = args[0], args[1]
    hits = [r for r in search("", "+asset_base_id:" + base) if r.get("assetBaseId") == base]
    if not hits:
        raise SystemExit("not found: " + base)
    r = hits[0]
    if r.get("license") != "cc_zero" or not r.get("isFree"):
        raise SystemExit("REFUSED %s: licence %s free %s" % (base, r.get("license"), r.get("isFree")))
    name = re.sub(r"[^A-Za-z0-9]+", "_", r.get("name") or "asset")[:40].strip("_")
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    json.dump(r, open(os.path.join(d, "asset.json"), "w"), indent=1)
    files = {f.get("fileType"): f for f in r.get("files", [])}
    f = files.get("gltf") or files.get("blend")
    if not f:
        raise SystemExit("no gltf or blend file for " + base)
    meta = json.loads(urllib.request.urlopen(urllib.request.Request(f["downloadUrl"] + "?scene_uuid=" + str(uuid.uuid4()),
                                                                     headers={"User-Agent": "asset-fetch/1.0"}), timeout=60).read())
    url = meta["filePath"]
    p = os.path.join(d, "model" + os.path.splitext(url.split("?")[0])[1])
    subprocess.run(["curl", "-s", "-f", "-L", "--max-time", "900", "-o", p, url], check=True)
    open(os.path.join(d, "CREDITS.txt"), "w").write("%s | %s | CC0 (BlenderKit) | https://www.blenderkit.com/get-blenderkit/%s/\n" % (
        r.get("name"), (r.get("author") or {}).get("fullName"), base))
    print("GOT", p, os.path.getsize(p), "bytes")


main()

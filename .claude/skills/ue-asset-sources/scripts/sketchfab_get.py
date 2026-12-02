"""sketchfab_get.py: search Sketchfab and download one hand-picked CC0 / CC BY model, with the licence checks done first.
The API token comes from $SKETCHFAB_TOKEN or the file $SKETCHFAB_TOKEN_FILE (default ~/.config/sketchfab/token);
it is read at call time and never printed. A free Sketchfab account gives a token (Settings > Password & API).

  python sketchfab_get.py search WORDS... [--cat cultural-heritage-history] [--license cc0|by]
        one page of results, each with its licence and a verdict (OK, or NO: and why)
  python sketchfab_get.py get UID OUT_DIR
        checks the model again, then downloads its glTF zip, model.json and CREDITS.txt into OUT_DIR/UID/

Downloads are one hand-picked UID per call (Sketchfab's terms). Never loop 'get' over search results.
Refused: any licence but CC0 / CC BY, NoAI-type tags, a description that restricts use, paid or non-downloadable models.
Still check by eye: brands, logos and other people's characters are not caught here."""
import json, os, re, sys, urllib.parse, urllib.request

API = "https://api.sketchfab.com/v3"
BAD_TAGS = {"noai", "no-ai", "notforai", "not-for-ai", "no_ai", "noaitraining", "createdwithai", "ai-generated", "aigenerated"}
# "no ai" with a space or hyphen as whole words only (a substring test refuses "piano air" or "casino aisle");
# joined forms (noai, noaitraining, no_ai) anywhere. Use restrictions as authors really write them: "personal use only",
# "not for commercial use", "non commercial" (space, hyphen or joined), "no commercial use", "private use", "editorial use"
# ("free for personal and commercial use" does not match)
BAD_DESC = re.compile(r"\b(not for ai|no[ -]ai|non[ -]?commercial|not for (any )?commercial|no commercial|personal use"
                      r"|private use|editorial use|do not use for)\b|noai|no_ai")


def token():
    t = os.environ.get("SKETCHFAB_TOKEN")
    if t:
        return t.strip()
    return open(os.path.expanduser(os.environ.get("SKETCHFAB_TOKEN_FILE", "~/.config/sketchfab/token"))).read().strip()


def call(url):
    req = urllib.request.Request(url, headers={"Authorization": "Token " + token()})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def check(m):
    raw = str((m.get("license") or {}).get("slug") or (m.get("license") or {}).get("label") or "").lower()
    lic = "cc0" if "cc0" in raw else "by" if raw in ("by", "cc-by", "cc by", "cc attribution") else raw
    tags = {(t.get("slug") or t.get("name") or "").lower() for t in m.get("tags", [])}
    desc = (m.get("description") or "").lower()
    why = []
    if lic not in ("cc0", "by"):
        why.append("licence " + (raw or "unknown"))
    if tags & BAD_TAGS:
        why.append("tag " + ",".join(sorted(tags & BAD_TAGS)))
    if BAD_DESC.search(desc):
        why.append("description restricts use")
    if not m.get("isDownloadable"):
        why.append("not downloadable")
    if m.get("price"):
        why.append("paid")
    return lic, why


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "search":
        cat = args[args.index("--cat") + 1] if "--cat" in args else None
        lic = args[args.index("--license") + 1] if "--license" in args else "cc0"
        skip = {i + 1 for i, a in enumerate(args) if a.startswith("--")}
        words = " ".join(a for i, a in enumerate(args) if not a.startswith("--") and i not in skip)
        q = dict(type="models", q=words, downloadable="true", license=lic, count=24, sort_by="-likeCount")
        if cat:
            q["categories"] = cat
        for m in call(API + "/search?" + urllib.parse.urlencode(q)).get("results", []):
            l, why = check(m)
            print("%s  %-4s %-30s faces=%-9s %s | %s" % (m["uid"], l, "OK" if not why else "NO: " + "; ".join(why), m.get("faceCount"),
                                                         m["name"][:60], (m.get("user") or {}).get("displayName", "")[:30]))
    elif cmd == "get":
        uid, out = args[0], args[1]
        m = call(API + "/models/" + uid)
        lic, why = check(m)
        if why:
            raise SystemExit("REFUSED %s: %s" % (uid, "; ".join(why)))
        d = os.path.join(out, uid); os.makedirs(d, exist_ok=True)
        json.dump(m, open(os.path.join(d, "model.json"), "w"), indent=1)
        dl = call(API + "/models/" + uid + "/download")
        url = (dl.get("gltf") or dl.get("glb"))["url"]
        zp = os.path.join(d, "model_gltf.zip")
        with urllib.request.urlopen(url, timeout=600) as r, open(zp, "wb") as f:
            f.write(r.read())
        open(os.path.join(d, "CREDITS.txt"), "w").write("%s | %s | %s | %s\n" % (
            m["name"], (m.get("user") or {}).get("displayName"), (m.get("license") or {}).get("label"), m.get("viewerUrl")))
        print("GOT", uid, lic, os.path.getsize(zp), "bytes:", m["name"])


main()

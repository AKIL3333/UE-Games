"""meshy_retexture.py: new AI textures on an existing model (Meshy Retexture API), several looks per call. PAID:
each look is one task (10 credits at the time of writing). Only with the user's yes; state the looks and credits first.
The key comes from $MESHY_API_KEY or the file $MESHY_KEY_FILE (default ~/.config/meshy/key), read at call time, never
printed or written anywhere.

  python meshy_retexture.py MODEL.glb OUT_DIR --object "a seated stone statue of a monk" \
         [--looks looks.json] [--licence "CC0 (source page URL)"] [--dry-run] [--retry-failed]

looks.json: {"jade": "carved from polished green jade", "rusted_iron": "cast iron, heavily rusted", ...}
(default: the six looks below). Writes OUT_DIR/<look>/model.glb and SOURCE.json (prompt, task id, credits used,
source licence) per look; looks already done are skipped, and so are looks that failed before (their SOURCE.json
says so) unless --retry-failed: a retry costs credits again. --dry-run prints the prompts and the credit estimate only.
Prompts describe the object only: never the user, the project or the game's name."""
import argparse, base64, json, os, sys, time, urllib.request

API = "https://api.meshy.ai/openapi/v1/retexture"
CREDITS_PER_TASK = 10
DEFAULT_LOOKS = {
    "jade": "carved from polished green jade, smooth translucent stone, subtle veins",
    "rusted_iron": "cast iron, heavily rusted, orange and brown corrosion, pitted metal",
    "folk_toy": "painted wooden folk toy, bright red, yellow and blue enamel paint, simple patterns",
    "porcelain": "glossy white porcelain with cobalt blue hand-painted floral patterns",
    "mossy_stone": "weathered grey granite covered in green moss and lichen",
    "gold_leaf": "gilded with worn gold leaf over dark red lacquer",
}
NOTE = ", unbranded, no text, no logos"

ap = argparse.ArgumentParser()
ap.add_argument("model"); ap.add_argument("out"); ap.add_argument("--object", required=True)
ap.add_argument("--looks"); ap.add_argument("--licence", default=""); ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--retry-failed", action="store_true")
A = ap.parse_args()
looks = json.load(open(A.looks)) if A.looks else DEFAULT_LOOKS
def failed_before(k):
    p = os.path.join(A.out, k, "SOURCE.json")
    return os.path.exists(p) and json.load(open(p)).get("status") != "SUCCEEDED"


todo = {k: v for k, v in looks.items() if not os.path.exists(os.path.join(A.out, k, "model.glb"))
        and (A.retry_failed or not failed_before(k))}
for k in looks:
    if k not in todo and not os.path.exists(os.path.join(A.out, k, "model.glb")):
        print("SKIP", k, "failed before; --retry-failed to pay for it again")
for k, v in todo.items():
    print("LOOK", k, "|", "%s, %s%s" % (A.object, v, NOTE))
print("PLAN %d task(s), about %d credits" % (len(todo), len(todo) * CREDITS_PER_TASK))
if A.dry_run or not todo:
    sys.exit(0)


def key():
    k = os.environ.get("MESHY_API_KEY")
    return (k or open(os.path.expanduser(os.environ.get("MESHY_KEY_FILE", "~/.config/meshy/key"))).read()).strip()


def req(url, data=None):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                               headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=120) as resp:
        return json.loads(resp.read())


uri = "data:application/octet-stream;base64," + base64.b64encode(open(A.model, "rb").read()).decode()
tasks = {}
for look, style in todo.items():
    t = req(API, dict(model_url=uri, text_style_prompt="%s, %s%s" % (A.object, style, NOTE), enable_pbr=True, enable_original_uv=True))
    tasks[look] = t["result"]
    print("TASK", look, t["result"], flush=True)
spent = 0
for look, tid in tasks.items():
    while True:
        s = req(API + "/" + tid)
        if s.get("status") in ("SUCCEEDED", "FAILED", "CANCELED", "EXPIRED"):
            break
        time.sleep(15)
    d = os.path.join(A.out, look); os.makedirs(d, exist_ok=True)
    if s.get("status") == "SUCCEEDED":
        urllib.request.urlretrieve((s.get("model_urls") or {}).get("glb"), os.path.join(d, "model.glb"))
    spent += s.get("consumed_credits") or 0
    json.dump(dict(tool="Meshy Retexture API", task_id=tid, status=s.get("status"), prompt="%s, %s%s" % (A.object, todo[look], NOTE),
                   ai_model=s.get("ai_model"), consumed_credits=s.get("consumed_credits"), source_model=os.path.basename(A.model),
                   source_licence=A.licence), open(os.path.join(d, "SOURCE.json"), "w"), indent=1)
    print("DONE", look, s.get("status"), "credits", s.get("consumed_credits"), flush=True)
print("RETEXTURE_DONE credits used:", spent)

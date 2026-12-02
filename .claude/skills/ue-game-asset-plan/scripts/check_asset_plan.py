#!/usr/bin/env python3
"""Check a game's asset plan against the source catalogue, or list the sources that fit a style.

  python check_asset_plan.py Docs/asset_plan.md            check the plan; exit 1 if anything FAILs
  python check_asset_plan.py --style toon [--kind prop]    per kind: what to use, what fits after a style pass, what to avoid
  python check_asset_plan.py --styles                      list the style keys

Reads ue-asset-sources/references/sources.json (or --sources PATH). Standard library only.

The plan is the template in ../templates/asset_plan.md: profile lines such as "- **Style:** toon" and one table with
the columns # | Asset | Kind | Role | Source | Modification | Skill | Licence | Notes | Status.
FAIL: a banned source; a paid generator without the user's yes; a fallback source on a hero or close asset with no new
look; a source that clashes with the game's style on a hero or close asset (unless a style pass fixes it); colourless
prints with no look step; realistic games cast from stylised people (or the reverse); MetaHuman where the project does
not allow it; Rocketbox on a hero or close part with no reason given; a licence left as "per item" or one that bans use.
WARN: the softer versions of the above, heavy scans with no budget step, millimetre prints with no size step, an
unknown source, one source carrying most of the 3D rows, kinds of asset the plan leaves out, plant rows with no
Biome in the profile, and animal rigs or motion planned from Meshy or Tripo.

A new look must name the step that makes it: a row whose Modification only describes a look in words ("tint colder")
does not clear a FAIL; it needs the command, script or graph (restyle_asset.py --hue 20 --weather 0.4, mm_batch.sh
<graph>, a Material Maker graph). A row whose Status says done and that names its output file (RawAssets/...glb, .png,
.wav ...) FAILs when that file is not on disk.

Every WARN prints a key: WARN [rocketbox-face] row 3 (...). A project whose own rules decide one (its house cast, kits
authored by script) lists it in the profile, `- **Overrides:** rocketbox-face: the house cast is Rocketbox; one-source:
the kit is authored by script`; those warnings then print once as OVERRIDDEN with the reason, and the real ones stand
out. FAILs cannot be overridden.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SOURCES = os.path.join(HERE, "..", "..", "ue-asset-sources", "references", "sources.json")
KINDS = ["prop", "plant", "building", "vehicle", "statue", "human", "creature", "motion", "surface", "sky", "image", "sound",
         "music", "voice", "font", "ui"]
THREE_D = {"prop", "plant", "building", "vehicle", "statue", "human", "creature"}
ROLES = ["hero", "close", "mid", "background"]
LOOK = ["--mm", "material maker", "clay", "tint", "--hue", "hue ", "recolour", "recolor", "weather", "retexture",
        "repaint", "paint", "voxel", "lowpoly", "low-poly", "outline", "toon", "re-dress", "redress", "new surface"]
SHAPE = ["squash", "twist", "taper", "voxel", "lowpoly", "low-poly", "kitbash", "recombine", "new silhouette"]
BUDGET = ["max-tris", "instant meshes", "decimate", "lowpoly", "low-poly", "voxel", "budget", "remesh"]
SIZE = ["--height", "--scale", "scale to", "real size", "resize"]
# a step that can be run: a script or graph file, or a named tool (a bare --flag does not say which tool runs it)
RUNNABLE = re.compile(r"([\w./-]+\.(py|sh|gd|ptex|blend|bat|ps1)\b|material maker|\bmm_\w+|"
                      r"instant meshes|\bblender\b|\bsubstance\b)", re.I)
OUTPUT = re.compile(r"([\w./\\-]+\.(glb|gltf|fbx|obj|uasset|png|jpg|jpeg|exr|tga|wav|ogg|flac|mp3|ttf|otf))\b", re.I)
DONE = re.compile(r"^\s*(done|built|made|in game|imported|finished)\b", re.I)
BAD_LICENCE = re.compile(r"(\bnc\b|-nc\b|non-?commercial|\bnd\b|-nd\b|no ?deriv|-sa\b|share-?alike|free for games|"
                         r"editorial|personal use)", re.I)
ANIMAL = re.compile(r"\b(animal|quadruped|wolf|wolves|dog|deer|horse|cat|fox|bear|cow|pig|sheep|goat|pups?|puppy|lion|tiger|"
                    r"boar|elk|moose|rabbit|hare|rat|mouse|mice)s?\b", re.I)
HOLD = re.compile(r"\b(held|holds|holding|grip|gripped|grasp(s|ed)?|carr(y|ies|ied|ying)|pick(s|ed)? up|pour(s|ed|ing)?|"
                  r"ladle|chopsticks?|spoon|eats?|eating|wield(s|ed)?|hands? (it )?over|in (his|her|their|the) hands?|"
                  r"first-person hands?)\b", re.I)
near_role = lambda role: role in ("hero", "close")   # a hold seen from mid or background needs no grip
REQUIRED = ["Game", "Camera", "Nearest camera distance", "Style", "Setting", "Cast", "MetaHuman allowed",
            "Paid generators"]


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    pats = []
    for s in d["sources"]:
        for a in s["aliases"]:
            pats.append((re.compile(r"(?<![a-z0-9])" + re.escape(a.lower()) + r"(?![a-z0-9])"), len(a), s))
    return d, pats


def match(text, pats):
    """The source named first in the cell (ties: the longest alias)."""
    t = text.lower(); best = None
    for rx, n, s in pats:
        m = rx.search(t)
        if m and (best is None or (m.start(), -n) < (best[0], -best[1])):
            best = (m.start(), n, s)
    return best[2] if best else None


def has(text, words):
    t = text.lower()
    return any(w in t for w in words)


def advise(d, style, kind=None):
    if style not in d["styles"]:
        raise SystemExit("unknown style %r; one of: %s" % (style, ", ".join(d["styles"])))
    st = d["styles"][style]
    print("STYLE %s: %s" % (style, st["desc"]))
    if st["fix"]:
        print("  style-pass words (ue-asset-modifier):", ", ".join(st["fix"]))
    order = {"preferred": 0, "neutral": 1, "fallback": 2, "paid": 3}
    for k in ([kind] if kind else KINDS):
        use, after, avoid = [], [], []
        for s in d["sources"]:
            if k not in s["kinds"] or s["tier"] == "banned":
                continue
            tag = "%s [%s]" % (s["name"], s["tier"] + (", user's yes" if s["tier"] == "paid" else ""))
            if style in s["bad_for"]:
                (after if style in s["fix_ok"] else avoid).append((order[s["tier"]], "%s: %s" % (tag, s["bad_for"][style])))
            else:
                good = style in s["good_for"]
                use.append((order[s["tier"]] * 2 + (0 if good else 1), tag + ("" if good else " (fits on merit)")))
        if not (use or after or avoid):
            continue
        print("\n%s" % k.upper())
        for _, t in sorted(use):
            print("  use    ", t)
        for _, t in sorted(after):
            print("  restyle", t, "-> only after a style pass")
        for _, t in sorted(avoid):
            print("  avoid  ", t)


def parse(path):
    prof, rows, head = {}, [], None
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^\s*[-*]\s*\*\*(.+?):?\*\*:?\s*(.*)$", line)
        if m and head is None:
            prof[m.group(1).strip().rstrip(":")] = m.group(2).strip()
            continue
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            low = [c.lower() for c in cells]
            if head is None and "asset" in low and "source" in low:
                head = low; continue
            if head is not None and not set(line.strip()) <= set("|-: "):
                if len(cells) < len(head):
                    cells += [""] * (len(head) - len(cells))
                rows.append({h if h != "license" else "licence": c for h, c in zip(head, cells)})
        elif head is not None and rows and line.startswith("#"):
            break
    return prof, rows


def check(d, pats, path):
    prof, rows = parse(path)
    fails, warns, overridden = [], [], {}
    over = {}
    for part in re.split(r";", prof.get("Overrides", "")):
        k, _, why = part.partition(":")
        if k.strip() and not k.strip().startswith("<") and k.strip().lower() not in ("none", "-", "n/a"):
            over[k.strip().lower()] = why.strip() or "the project's rules"
    F = lambda r, msg: fails.append("FAIL %s: %s" % (r, msg))

    def W(r, key, msg):
        if key in over:
            overridden[key] = overridden.get(key, 0) + 1
        else:
            warns.append("WARN [%s] %s: %s" % (key, r, msg))
    look_done = lambda mod: has(mod, LOOK) and RUNNABLE.search(mod) is not None
    for k in REQUIRED:
        if not prof.get(k) or prof[k].lower().startswith(("tbd", "?", "<")):
            F("profile", "fill in '%s' (read the brief and board; mark guesses 'assumed')" % k)
    if not prof.get("Look card") or prof["Look card"].startswith("<"):
        W("profile", "look-card", "draw the look card (ue-lighting-and-cinematics look_card.py) and name the target look: surfaces and colours are chosen to sit in its palette")
    biome = prof.get("Biome", "")
    if not biome or biome.startswith("<"):
        W("profile", "biome", "name the Biome (climate, plant life, signature species), or 'none' for interiors: plants are chosen by it")
    style = next((s for s in d["styles"] if re.search(r"\b%s\b" % s, prof.get("Style", "").lower())), None)
    if prof.get("Style") and not style:
        F("profile", "Style must name one of: %s" % ", ".join(d["styles"]))
    cast = prof.get("Cast", "").lower()
    realistic = "realistic" in cast
    stylised = "stylised" in cast or "stylized" in cast
    mh_ok = prof.get("MetaHuman allowed", "").lower().startswith("yes")
    paid = prof.get("Paid generators", "").lower()
    if not rows:
        F("plan", "no asset table found (columns: # | Asset | Kind | Role | Source | Modification | Skill | Licence | Notes | Status)")
    count3d, hero_tiers, kinds_seen, held = {}, {}, set(), []
    for i, r in enumerate(rows, 1):
        name = "row %s (%s)" % (r.get("#") or i, r.get("asset", "?"))
        kind = r.get("kind", "").lower().strip(); role = r.get("role", "").lower().strip()
        src_txt = r.get("source", ""); mod = r.get("modification", ""); notes = r.get("notes", "")
        lic = r.get("licence", ""); every = " ".join(r.values()).lower()
        kinds_seen.add(kind)
        if kind not in ("human", "creature", "motion") and near_role(role) and HOLD.search(r.get("asset", "") + " " + mod + " " + notes):
            held.append(r.get("#") or str(i))
        if kind == "plant" and (not biome or biome.startswith("<") or biome.lower().startswith("none")):
            W(name, "biome", "a plant row with no Biome in the profile: pick species by biome (ue-asset-sources catalogue, 'Plants and trees')")
        if kind not in KINDS:
            W(name, "kind", "kind %r is not one of %s" % (kind, ", ".join(KINDS)))
        if role not in ROLES:
            F(name, "role must be hero, close, mid or background")
        status = r.get("status", "")
        if DONE.search(status):
            outputs = OUTPUT.findall(status)
            modified = mod.strip().lower() not in ("", "none", "-", "as is", "as-is")
            if modified and not outputs:
                # Older plans name the generated file in the modification or notes.
                outputs = OUTPUT.findall(mod + " " + notes)
                if not outputs:
                    W(name, "output", "Status says done: name the file the modification made (e.g. RawAssets/generated/<name>.glb) "
                                      "so the check can see it exists")
            root = os.path.dirname(os.path.dirname(os.path.abspath(path)))
            for filename, _ in outputs:
                if not os.path.isfile(os.path.join(root, filename)):
                    F(name, "Status says done but its output %s is not on disk (paths are from the project folder)" % filename)
        near = role in ("hero", "close")
        s = match(src_txt, pats)
        if s is None:
            W(name, "unknown-source", "source %r is not in sources.json: read its licence on the item's page, then add it to the catalogue and sources.json" % src_txt)
            if not lic:
                F(name, "licence is empty")
            elif BAD_LICENCE.search(lic):
                F(name, "licence %r does not allow this use" % lic)
            continue
        tier = s["tier"]
        if tier == "banned":
            F(name, "%s is not usable (%s)" % (src_txt, s["licence"])); continue
        if tier == "paid" or has(mod, ["meshy", "tripo", "rodin"]):
            if paid.startswith("no"):
                F(name, "the project rules out paid generators")
            elif not re.search(r"user'?s? (yes|approv)|approved by the user", every):
                F(name, "paid generator: write \"user yes\" in Notes only after the user agreed to this asset and its credits")
        if kind in ("creature", "motion") and ANIMAL.search(r.get("asset", "") + " " + notes) \
                and has(src_txt + " " + mod, ["meshy", "tripo"]) and has(kind + " " + mod + " " + notes, ["rig", "anim", "motion", "gait", "walk"]):
            W(name, "animal-generator", "Meshy rigs and animates humanoids only, and Tripo's quadruped rig is untested: plan the animal's gait in our own "
                    "code (ue-character-locomotion references/animals.md), or a one-animal trial before spending credits")
        if kind in THREE_D:
            count3d[s["name"]] = count3d.get(s["name"], 0) + 1
        if near:
            hero_tiers[tier] = hero_tiers.get(tier, 0) + 1
            if not notes:
                W(name, "notes", "say in Notes why this source fits the game")
        if kind and kind in KINDS and s["kinds"] and kind not in s["kinds"]:
            W(name, "source-kind", "%s is not listed as holding %s assets" % (s["name"], kind))
        # look and style
        if tier == "fallback" and near and kind in THREE_D | {"surface"}:
            if not has(mod, LOOK):
                F(name, "%s is a fallback (stock) source on a %s asset: give it a new look (ue-asset-modifier) or pick a preferred source" % (s["name"], role))
            elif not look_done(mod):
                F(name, "the new look is only described: name the command, script or graph that makes it (e.g. restyle_asset.py "
                        "--hue 20 --weather 0.4, or a Material Maker graph), so it can be run and checked")
            elif role == "hero" and kind in THREE_D - {"human"} and not has(mod, SHAPE):
                W(name, "fallback-shape", "a fallback hero also wants a shape change (squash, twist, taper, kitbash), not only a new surface")
        if tier == "fallback" and near and kind in ("music", "font", "sound"):
            W(name, "fallback-signature", "%s is a fallback; the game's signature %s is better from a preferred source" % (s["name"], kind))
        if "recognisable" in s["flags"] and tier != "fallback" and near and not has(mod, LOOK):
            W(name, "recognisable", "%s has a recognisable house style: restyle it or keep it out of close-ups" % s["name"])
        if style and style in s["bad_for"]:
            fixed = style in s["fix_ok"] and has(mod, d["styles"][style]["fix"])
            if not fixed:
                msg = "%s clashes with a %s game (%s)%s" % (s["name"], style, s["bad_for"][style],
                      "; a style pass fixes it: %s" % ", ".join(d["styles"][style]["fix"]) if style in s["fix_ok"] else "; pick another source")
                (F if near else W)(name, msg)
        if "no_colour" in s["flags"] and not look_done(mod):
            F(name, "%s arrives without colour: give it a surface and name the step (--mm, --clay, --weather, --hue)" % s["name"])
        if "heavy" in s["flags"] and not has(mod, BUDGET):
            W(name, "heavy", "%s scans are heavy: add a budget step (--max-tris, Instant Meshes)" % s["name"])
        if ("mm_units" in s["flags"] or "oversize" in s["flags"]) and not has(mod, SIZE):
            W(name, "size", "%s arrives at the wrong size: add --height or --scale" % s["name"])
        if "z_up" in s["flags"] and "restyle" in mod.lower() and "obj-up" not in mod.lower():
            W(name, "z-up", "%s OBJs are Z-up: pass --obj-up Z to restyle_asset.py" % s["name"])
        if "project_allow" in s["flags"] and not mh_ok:
            F(name, "%s only where the project allows it (profile: MetaHuman allowed)" % s["name"])
        # people
        if kind == "human":
            if realistic and s["name"] in ("100Avatars", "KayKit", "Quaternius"):
                F(name, "the cast is realistic: %s people are stylised" % s["name"])
            if stylised and s["name"] in ("MetaHuman", "Microsoft Rocketbox", "MakeHuman", "Anny") and not has(mod, LOOK):
                W(name, "stylised-cast", "the cast is stylised: %s people are realistic; restyle them or pick a stylised source" % s["name"])
            if s["name"] == "Microsoft Rocketbox" and near and not notes:
                F(name, "Rocketbox is the fallback for people: say in Notes why no preferred source can cast this part")
        # licence
        if not lic:
            F(name, "licence is empty: copy the wording from the item's page")
        elif re.search(r"per (item|model|object|thing|entry|file|sound|instrument)", lic, re.I):
            F(name, "licence says %r: read the item's own page and write its licence" % lic)
        elif BAD_LICENCE.search(lic):
            F(name, "licence %r does not allow this use" % lic)
        if not r.get("skill"):
            W(name, "skill", "name the skill that builds it (ue-asset-modifier, ue-characters-and-assets, ue-tool-*)")
    n3d = sum(count3d.values())
    if n3d >= 6:
        top, c = max(count3d.items(), key=lambda x: x[1])
        if c * 2 > n3d:
            W("plan", "one-source", "%s carries %d of %d 3D rows: mix in other preferred sources so the game has its own look" % (top, c, n3d))
    if held:
        skills = " ".join(r.get("skill", "") for r in rows).lower()
        if "control-rig-grips" not in skills:
            W("plan", "grips", "row(s) %s are held on camera: name ue-tool-control-rig-grips in their Skill column (a starter kit's grip "
                      "is a fail, not a fallback)" % ", ".join(held))
        humans = [(i, r) for i, r in enumerate(rows, 1) if r.get("kind", "").lower().strip() == "human"
                  and "metahuman" not in r.get("source", "").lower()]   # a MetaHuman keeps its own skinning
        if humans and not any("rigify" in r.get("skill", "").lower() for i, r in humans):
            W("plan", "rigify", "props are held on camera but no human row names ue-tool-rigify: add it to each holder's row (its weights "
                      "on the character's own skeleton, before the grips)")
    for i, r in enumerate(rows, 1):
        rname = "row %s (%s)" % (r.get("#") or i, r.get("asset", "?"))
        mh = "metahuman" in r.get("source", "").lower()
        human_near = r.get("kind", "").lower().strip() == "human" and r.get("role", "").lower().strip() in ("hero", "close")
        if r.get("kind", "").lower().strip() == "human" \
                and HOLD.search(r.get("asset", "") + " " + r.get("modification", "") + " " + r.get("notes", "")):
            if mh and "control-rig-grips" not in r.get("skill", "").lower():
                W(rname, "grips", "this MetaHuman's hands hold things on camera: add ue-tool-control-rig-grips (it keeps its own "
                         "skinning; Rigify only if its hands fail the grips bench)")
            elif not mh and "rigify" not in r.get("skill", "").lower():
                W(rname, "rigify", "this character's hands hold things on camera: add ue-tool-rigify (its weights on its own "
                         "skeleton) and ue-tool-control-rig-grips")
        if human_near and mh and "blend" not in r.get("modification", "").lower():
            W(rname, "metahuman-blend", "a hero face is never a MetaHuman preset as shipped: blend two presets or more "
                     "(metahuman_variants.py) and write the presets and weights in Notes")
        if human_near and "rocketbox" in r.get("source", "").lower():
            W(rname, "rocketbox-face", "Rocketbox faces are fixed and shared by every game that uses the library: keep them in crowds and "
                     "the background, or cast this part from MetaHuman, MakeHuman or Anny")
    for k in ("surface", "sound", "music", "font"):
        if k not in kinds_seen:
            W("plan", "missing-kind", "no %s rows: if the game needs %s, plan them too" % (k, k))
    for line in fails + warns:
        print(line)
    for k, n in sorted(overridden.items()):
        print("OVERRIDDEN [%s] %d warning(s): %s" % (k, n, over[k]))
    for k in sorted(set(over) - set(overridden)):
        print("NOTE Overrides names %r but no warning has that key (keys print in brackets on WARN lines)" % k)
    near = sum(hero_tiers.values())
    print("%s rows=%d hero/close=%d (preferred %d, neutral %d, fallback %d, paid %d) fails=%d warns=%d overridden=%d" % (
        "PLAN_FAIL" if fails else "PLAN_OK", len(rows), near, hero_tiers.get("preferred", 0),
        hero_tiers.get("neutral", 0), hero_tiers.get("fallback", 0), hero_tiers.get("paid", 0), len(fails), len(warns),
        sum(overridden.values())))
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="?"); ap.add_argument("--style"); ap.add_argument("--kind")
    ap.add_argument("--styles", action="store_true"); ap.add_argument("--sources", default=DEFAULT_SOURCES)
    a = ap.parse_args()
    d, pats = load(a.sources)
    if a.styles:
        for k, v in d["styles"].items():
            print("%-10s %s" % (k, v["desc"]))
        return 0
    if a.style:
        advise(d, a.style, a.kind); return 0
    if not a.plan:
        ap.error("give a plan file, --style or --styles")
    return check(d, pats, a.plan)


if __name__ == "__main__":
    sys.exit(main())

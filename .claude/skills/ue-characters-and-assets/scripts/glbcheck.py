#!/usr/bin/env python3
"""Checks a GLB before Unreal imports it, for the export faults that cost days because Unreal imports them without an error.

    python3 glbcheck.py <file.glb | dir> ... [--allow-offsets] [--allow-no-uv]      one line per file; exits 1 if any file FAILs

FAIL when:
  - a primitive has no TEXCOORD_0, or a constant one (every vertex at one UV): a costume or hair card whose UVs exported as
    TEXCOORD_1 (the joined piece's UV layer had another name) renders at (0,0) in Unreal: flat colour, invisible cards;
  - a primitive's COLOR_0 is constant while it also has COLOR_1: Blender's exporter in "ACTIVE" mode wrote an all-white COLOR_0
    beside the real colour layer, and Unreal reads COLOR_0 (baked AO and terrain masks silently gone). Export by name instead:
    export_vertex_color="NAME", export_vertex_color_name="Col", export_all_vertex_colors=False;
  - a primitive's positions span under 1 cm: the body collapsed to a point (an FBX take that keys the armature's 0.01 scale,
    re-evaluated by the exporter: clear animation_data and delete the actions right after an FBX import);
  - a mesh node (not a skinned one) is translated off the origin: a kit piece is placed by its pivot, and a review layout that
    shifted pieces before a re-export put them 51-60 m from where the game draws them. --allow-offsets skips this for files
    whose pieces are meant to sit apart.
NOTE (printed, not failed): a second UV set (TEXCOORD_1), a constant COLOR_0 with no COLOR_1, a node scaled under 0.05.
--allow-no-uv turns "no TEXCOORD_0" into a note, for kits whose pieces are coloured by vertex colour alone and sample no texture.
A file that cannot be parsed (still being written) is NOT_READY. Pure standard library, so Unreal's own Python can import it
and refuse an import: `import glbcheck; status, problems, notes = glbcheck.check(path)`.
"""
import json, os, struct, sys

CTYPE = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    with open(path, "rb") as f: data = f.read()
    if len(data) < 20 or data[:4] != b"glTF": raise ValueError("not a GLB")
    total = struct.unpack_from("<I", data, 8)[0]
    if total > len(data): raise ValueError("truncated (%d of %d bytes)" % (len(data), total))
    off = 12; js = None; binc = b""
    while off + 8 <= total:
        ln, typ = struct.unpack_from("<II", data, off); chunk = data[off + 8: off + 8 + ln]
        if typ == 0x4E4F534A: js = json.loads(chunk.decode("utf-8"))
        elif typ == 0x004E4942: binc = chunk
        off += 8 + ln
    if js is None: raise ValueError("no JSON chunk")
    return js, binc


def accessor_range(js, binc, idx):
    """(min, max) per component of an accessor, read from the data when the accessor does not state them"""
    a = js["accessors"][idx]
    if "min" in a and "max" in a: return a["min"], a["max"], a["count"]
    if "bufferView" not in a: return [0], [0], a["count"]
    bv = js["bufferViews"][a["bufferView"]]; ch, sz = CTYPE[a["componentType"]]; n = NCOMP[a["type"]]
    stride = bv.get("byteStride", sz * n); base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    lo = [float("inf")] * n; hi = [float("-inf")] * n
    for i in range(a["count"]):
        vals = struct.unpack_from("<" + ch * n, binc, base + i * stride)
        for k in range(n): lo[k] = min(lo[k], vals[k]); hi[k] = max(hi[k], vals[k])
    return lo, hi, a["count"]


def constant(lo, hi): return all(abs(h - l) < 1e-6 for l, h in zip(lo, hi))


def check(path, allow_offsets=False, allow_no_uv=False):
    """returns (status, problems, notes): status OK | FAIL | NOT_READY"""
    try: js, binc = read_glb(path)
    except Exception as e: return "NOT_READY", [str(e)[:120]], []
    probs, notes = [], []
    mats = js.get("materials", [])
    for mi, m in enumerate(js.get("meshes", [])):
        for pi, p in enumerate(m.get("primitives", [])):
            at = p.get("attributes", {}); mat = p.get("material")
            slot = mats[mat].get("name", "?") if mat is not None and mat < len(mats) else "?"
            where = "%s/prim%d(%s)" % (m.get("name", "mesh%d" % mi), pi, slot)
            try:
                if "POSITION" in at:
                    lo, hi, cnt = accessor_range(js, binc, at["POSITION"])
                    if cnt > 3 and max(h - l for l, h in zip(lo, hi)) < 0.01: probs.append(where + " spans under 1 cm (collapsed to a point?)")
                if "TEXCOORD_0" not in at: (notes if allow_no_uv else probs).append(where + " has no TEXCOORD_0")
                else:
                    lo, hi, cnt = accessor_range(js, binc, at["TEXCOORD_0"])
                    if cnt > 1 and constant(lo, hi): probs.append(where + " has a CONSTANT TEXCOORD_0 %s" % [round(x, 4) for x in lo])
                if "TEXCOORD_1" in at: notes.append(where + " also has TEXCOORD_1")
                if "COLOR_0" in at:
                    lo, hi, cnt = accessor_range(js, binc, at["COLOR_0"])
                    if cnt > 1 and constant(lo, hi):
                        if "COLOR_1" in at: probs.append(where + " has a constant COLOR_0 beside COLOR_1 (Unreal reads COLOR_0; export the colour layer by name)")
                        else: notes.append(where + " COLOR_0 is one constant colour")
            except Exception as e:
                probs.append(where + " unreadable accessor " + str(e)[:60])
    for nd in js.get("nodes", []):
        s = nd.get("scale")
        if s and min(abs(x) for x in s) < 0.05: notes.append("node %s scaled %s" % (nd.get("name", "?"), [round(x, 4) for x in s]))
        if allow_offsets or "mesh" not in nd or "skin" in nd: continue      # bones carry their own offsets
        t = nd.get("translation") or [0, 0, 0]
        if max(abs(x) for x in t) > 1e-3: probs.append("node %s translated %s" % (nd.get("name", "?"), [round(x, 3) for x in t]))
    return ("FAIL" if probs else "OK"), probs, notes


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; allow = "--allow-offsets" in sys.argv; nouv = "--allow-no-uv" in sys.argv
    if not args: print(__doc__); sys.exit(0 if ("-h" in sys.argv or "--help" in sys.argv) else 2)
    files = []
    for a in args:
        if os.path.isdir(a):
            for d, _, fs in os.walk(a): files += [os.path.join(d, f) for f in fs if f.lower().endswith(".glb")]
        else: files.append(a)
    bad = 0
    for f in sorted(files):
        st, probs, notes = check(f, allow, nouv)
        print("GLB_%s %s%s" % (st, f, ("  " + " | ".join(probs + notes)) if probs or notes else ""))
        bad += st == "FAIL"
    print("GLBCHECK files=%d failed=%d" % (len(files), bad))
    sys.exit(1 if bad else 0)

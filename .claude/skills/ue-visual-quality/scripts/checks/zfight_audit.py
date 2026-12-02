#!/usr/bin/env python3
"""zfight_audit.py: coplanar overlapping faces INSIDE each mesh of a kit, between different material slots: the cause of
z-fighting that strobes on every frame under TSR's sub-pixel jitter (a chrome frame on a panel, an LED strip on a rack).
blender/check_geo.py covers coplanar pairs BETWEEN separate parts; this covers one mesh's own slots.

    python zfight_audit.py <kit dir or .glb files...> [--area 1e-4] [--tol 0.0005]
    python zfight_audit.py --selftest

Per mesh, triangles are grouped by plane (normal up to sign, rounded; offset within --tol m). Within a plane, the faces of
two different material slots that face the same way and overlap by more than --area m2 fight for the same pixels (faces
back to back are never both seen). Prints a ZFIGHT line per mesh and slot pair (area, where) and
ZFIGHT_DONE meshes=<n> bad=<n>; exit 1 when any mesh is bad.
A hit on faces buried inside the model is never seen: check where it is before fixing. Fix: delete the hidden face, or move
one surface 0.5-1 mm off the other along its normal.
Reads binary glTF (.glb) without Draco or meshopt compression; positions in metres as exported. Needs NumPy and shapely
(the tools venv from install_tools.sh has both).
"""
import argparse, glob, json, os, struct, sys
import numpy as np


def _acc(j, b0, buf, i, n):
    a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
    off = b0 + bv.get("byteOffset", 0) + a.get("byteOffset", 0); item = np.dtype(dt).itemsize * n
    stride = bv.get("byteStride", item)
    if stride == item:
        arr = np.frombuffer(buf[off:off + a["count"] * item], dt)
    else:   # interleaved buffer
        arr = np.concatenate([np.frombuffer(buf[off + k * stride: off + k * stride + item], dt) for k in range(a["count"])])
    return arr.reshape(a["count"], n) if n > 1 else arr


def _node_mats(j):
    """mesh index -> list of world matrices (the nodes that place it)."""
    def local(nd):
        if "matrix" in nd: return np.array(nd["matrix"], float).reshape(4, 4).T
        T = np.eye(4); T[:3, 3] = nd.get("translation", [0, 0, 0])
        x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        M = np.eye(4); M[:3, :3] = R * np.array(nd.get("scale", [1, 1, 1]))
        return T @ M
    out = {}
    def walk(i, P):
        nd = j["nodes"][i]; W = P @ local(nd)
        if "mesh" in nd: out.setdefault(nd["mesh"], []).append(W)
        for c in nd.get("children", []): walk(c, W)
    roots = j["scenes"][j.get("scene", 0)]["nodes"] if j.get("scenes") else range(len(j.get("nodes", [])))
    for r in roots: walk(r, np.eye(4))
    return out


def load(path):
    """-> {mesh name: [(triangle 3x3 world, material)]}"""
    buf = open(path, "rb").read()
    if buf[:4] != b"glTF": raise ValueError("not a binary glTF")
    L = struct.unpack("<I", buf[12:16])[0]; j = json.loads(buf[20:20 + L]); b0 = 20 + L + 8
    if set(j.get("extensionsUsed", [])) & {"KHR_draco_mesh_compression", "EXT_meshopt_compression"}:
        raise ValueError("compressed glTF (Draco/meshopt): export without compression")
    mats = _node_mats(j); out = {}
    for mi, m in enumerate(j.get("meshes", [])):
        for k, Wm in enumerate(mats.get(mi, [np.eye(4)])):
            tris = []
            for si, p in enumerate(m["primitives"]):
                if p.get("mode", 4) != 4: continue
                P = _acc(j, b0, buf, p["attributes"]["POSITION"], 3).astype(np.float64)
                P = (np.c_[P, np.ones(len(P))] @ Wm.T)[:, :3]
                I = _acc(j, b0, buf, p["indices"], 1).astype(np.int64) if "indices" in p else np.arange(len(P))
                for t in I.reshape(-1, 3): tris.append((P[t], p.get("material", si)))
            out["%s%s" % (m.get("name", "mesh%d" % mi), "" if k == 0 else "#%d" % k)] = tris
    return out


def audit(tris, area=1e-4, tol=0.0005):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    groups = {}
    for T, mat in tris:
        nrm = np.cross(T[1] - T[0], T[2] - T[0]); a = np.linalg.norm(nrm)
        if a < 1e-12: continue
        nrm = nrm / a; sgn = 1.0; k = int(np.argmax(np.abs(nrm)))
        if nrm[k] < 0: nrm = -nrm; sgn = -1.0
        groups.setdefault((tuple(np.round(nrm, 3)), round(float(np.dot(nrm, T[0])) / tol)), []).append((T, mat, sgn))
    hits = []
    for key, L in groups.items():
        if len({m for _, m, _ in L}) < 2: continue
        nrm = np.array(key[0]); u = np.cross(nrm, [0, 0, 1] if abs(nrm[2]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u)
        v = np.cross(nrm, u); by = {}
        for T, mat, sgn in L:
            poly = Polygon([(float(np.dot(p, u)), float(np.dot(p, v))) for p in T])
            if poly.is_valid and poly.area > 0: by.setdefault((mat, sgn), []).append(poly)
        ks = list(by); U = {k2: unary_union(by[k2]) for k2 in ks}
        for i in range(len(ks)):
            for j2 in range(i + 1, len(ks)):
                (ma, sa), (mb, sb) = ks[i], ks[j2]
                if sa != sb or ma == mb: continue
                inter = U[ks[i]].intersection(U[ks[j2]])
                if inter.area > area:
                    c = inter.centroid; at = nrm * key[1] * tol + u * c.x + v * c.y
                    hits.append((ma, mb, inter.area, tuple(float(x) for x in key[0]), tuple(round(float(x), 3) for x in at)))
    return hits


def run(files, area, tol):
    bad = n = 0
    for f in files:
        try:
            meshes = load(f)
        except (ValueError, KeyError) as e:
            print("ZFIGHT_PROBLEM %s: %s" % (f, e)); bad += 1; continue
        for name, tris in meshes.items():
            n += 1
            hits = audit(tris, area, tol)
            for ma, mb, ar, nrm, at in hits:
                print("ZFIGHT %s:%s slots %s/%s area %.4f m2 plane n=%s at %s" % (os.path.basename(f), name, ma, mb, ar, nrm, at))
            bad += bool(hits)
    print("ZFIGHT_DONE meshes=%d bad=%d" % (n, bad))
    return 1 if bad else 0


def _write_glb(path, prims):
    """prims: [(positions Nx3 float32, indices Mx3 uint32, material)] -> a one-mesh glb under a node moved 2 m in X."""
    blob = b""; acc = []; views = []; P = []
    for pos, idx, mat in prims:
        for arr, n, ct, tgt in ((pos.astype(np.float32), "VEC3", 5126, 34962), (idx.astype(np.uint32).ravel(), "SCALAR", 5125, 34963)):
            off = len(blob); data = arr.tobytes(); blob += data + b"\0" * (-len(data) % 4)
            views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": tgt})
            a = {"bufferView": len(views) - 1, "componentType": ct, "count": int(arr.shape[0]), "type": n}
            if n == "VEC3": a["min"] = arr.min(0).tolist(); a["max"] = arr.max(0).tolist()
            acc.append(a)
        P.append({"attributes": {"POSITION": len(acc) - 2}, "indices": len(acc) - 1, "material": mat})
    j = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"mesh": 0, "translation": [2, 0, 0]}], "meshes": [{"name": "panel", "primitives": P}],
         "materials": [{"name": "a"}, {"name": "b"}], "buffers": [{"byteLength": len(blob)}], "bufferViews": views, "accessors": acc}
    js = json.dumps(j).encode(); js += b" " * (-len(js) % 4)
    out = b"glTF" + struct.pack("<II", 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack("<I", len(js)) + b"JSON" + js
    out += struct.pack("<I", len(blob)) + b"BIN\0" + blob
    open(path, "wb").write(out)


def selftest():
    import tempfile
    d = tempfile.mkdtemp()
    quad = lambda x0, x1, z, flip=False: (np.array([[x0, 0, z], [x1, 0, z], [x1, 1, z], [x0, 1, z]], np.float32),
                                          np.array([[0, 2, 1], [0, 3, 2]] if flip else [[0, 1, 2], [0, 2, 3]], np.uint32))
    cases = {"fight": [(*quad(0, 1, 0), 0), (*quad(0.5, 0.8, 0), 1)],               # a strip on a panel, same plane
             "offset": [(*quad(0, 1, 0), 0), (*quad(0.5, 0.8, 0.001), 1)],          # the strip 1 mm proud
             "same_slot": [(*quad(0, 1, 0), 0), (*quad(0.5, 0.8, 0), 0)],
             "back_to_back": [(*quad(0, 1, 0), 0), (*quad(0.5, 0.8, 0, flip=True), 1)]}
    got = {}
    for k, prims in cases.items():
        p = os.path.join(d, k + ".glb"); _write_glb(p, prims)
        got[k] = audit(load(p)["panel"])
    assert len(got["fight"]) == 1 and abs(got["fight"][0][2] - 0.3) < 1e-6 and abs(got["fight"][0][4][0] - 2.65) < 1e-6, got["fight"]
    assert not got["offset"] and not got["same_slot"] and not got["back_to_back"], got
    print("zfight_audit PASS selftest (coplanar slots caught with area and place; 1 mm offset, one slot, back to back quiet)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*"); ap.add_argument("--area", type=float, default=1e-4)
    ap.add_argument("--tol", type=float, default=0.0005); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.paths: ap.error("a kit folder or .glb files")
    files = []
    for p in a.paths:
        files += sorted(glob.glob(os.path.join(p, "*.glb"))) if os.path.isdir(p) else [p]
    return run(files, a.area, a.tol)


if __name__ == "__main__":
    sys.exit(main())

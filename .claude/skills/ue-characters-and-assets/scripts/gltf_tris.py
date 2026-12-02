#!/usr/bin/env python3
"""Every triangle of a GLB in world space, with no Blender: a small reader the checks here share (make_ground_grid.py,
check_path_clear.py). Applies the whole node hierarchy (matrix or translation/rotation/scale), reads indexed and unindexed
triangle lists, strips and fans, and returns float64 arrays.

    import gltf_tris; T, names = gltf_tris.triangles("SM_Floor.glb", frame="zup")     # T: (n, 3, 3), names: (n,) "mesh/material"
    python3 gltf_tris.py <file.glb> [--frame zup|gltf]                                  # prints counts and bounds

frame="gltf" keeps glTF's own axes (+Y up). frame="zup" turns them into Blender's Z-up frame, which is how a kit authored in
Blender comes back: (x, y, z)_blender = (x, -z, y)_gltf. Unreal's importer turns Blender's y back (Unreal y = -Blender y), so a
plan written in Blender's frame needs one y flip in C++, not two (check one placed marker against a mesh landmark in the first
still). Compressed geometry (EXT_meshopt_compression, KHR_draco_mesh_compression) is refused: decode it in Blender first.
Needs numpy.
"""
import json, struct, sys

import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    b = open(path, "rb").read()
    if b[:4] != b"glTF": raise ValueError(f"{path}: not a GLB")
    off = 12; js = None; binc = b""
    while off + 8 <= len(b):
        ln, typ = struct.unpack_from("<II", b, off); chunk = b[off + 8: off + 8 + ln]
        if typ == 0x4E4F534A: js = json.loads(chunk.decode("utf-8"))
        elif typ == 0x004E4942: binc = chunk
        off += 8 + ln
    if js is None: raise ValueError(f"{path}: no JSON chunk")
    used = set(js.get("extensionsUsed", [])) & {"EXT_meshopt_compression", "KHR_draco_mesh_compression"}
    if used: raise ValueError(f"{path}: compressed geometry ({', '.join(sorted(used))}); decode it in Blender and re-export")
    return js, binc


def accessor(js, binc, i):
    a = js["accessors"][i]; n = NC[a["type"]]; dt = np.dtype(CT[a["componentType"]])
    if "bufferView" not in a: return np.zeros((a["count"], n), dt)
    bv = js["bufferViews"][a["bufferView"]]; base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride", 0) or dt.itemsize * n
    if stride == dt.itemsize * n: arr = np.frombuffer(binc, dt, a["count"] * n, base).reshape(-1, n)
    else: arr = np.stack([np.frombuffer(binc, dt, n, base + k * stride) for k in range(a["count"])])
    if a.get("normalized") and dt != np.float32: arr = arr.astype(np.float64) / np.iinfo(dt).max
    return arr


def quat_matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def local_matrix(nd):
    if "matrix" in nd: return np.array(nd["matrix"], np.float64).reshape(4, 4).T
    M = np.eye(4); M[:3, :3] = quat_matrix(nd.get("rotation", [0, 0, 0, 1])) * np.array(nd.get("scale", [1, 1, 1]))[None, :]
    M[:3, 3] = nd.get("translation", [0, 0, 0]); return M


def primitive_triangles(points, indices, mode):
    if mode == 4:  # TRIANGLES
        return points[indices[:len(indices) // 3 * 3].reshape(-1, 3)]
    if len(indices) < 3:
        return np.empty((0, 3, 3), dtype=points.dtype)
    if mode == 5:  # TRIANGLE_STRIP alternates winding at every vertex.
        faces = np.column_stack((indices[:-2], indices[1:-1], indices[2:]))
        faces[1::2] = faces[1::2][:, [1, 0, 2]]
    else:  # TRIANGLE_FAN shares its first vertex across all faces.
        centers = np.full_like(indices[2:], indices[0])
        faces = np.column_stack((centers, indices[1:-1], indices[2:]))
    triangles = points[faces]
    # Degenerate faces can join disconnected strips. They draw no surface.
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return triangles[np.any(normals != 0, axis=1)]


def triangles(path, frame="zup"):
    """(T, names): T (n, 3, 3) world-space triangles, names (n,) 'mesh/material' labels"""
    js, binc = read_glb(path)
    nodes = js.get("nodes", []); scenes = js.get("scenes", [{"nodes": list(range(len(nodes)))}])
    roots = scenes[js.get("scene", 0)].get("nodes", []) if scenes else []
    tris, names = [], []

    def walk(i, parent):
        nd = nodes[i]; M = parent @ local_matrix(nd)
        if "mesh" in nd:
            mesh = js["meshes"][nd["mesh"]]
            for p in mesh["primitives"]:
                mode = p.get("mode", 4)
                if mode not in (4, 5, 6): continue
                P = accessor(js, binc, p["attributes"]["POSITION"]).astype(np.float64)
                P = np.einsum("ij,kj->ik", P, M[:3, :3]) + M[:3, 3]      # einsum: macOS Accelerate's matmul raises false FP warnings
                I = accessor(js, binc, p["indices"]).reshape(-1).astype(np.int64) if "indices" in p else np.arange(len(P))
                t = primitive_triangles(P, I, mode)
                mi = p.get("material"); mat = js["materials"][mi].get("name", f"mat{mi}") if mi is not None else "-"
                tris.append(t); names.extend([f"{mesh.get('name', 'mesh')}/{mat}"] * len(t))
        for c in nd.get("children", []): walk(c, M)

    for r in roots: walk(r, np.eye(4))
    T = np.concatenate(tris) if tris else np.zeros((0, 3, 3))
    if frame == "zup": T = np.stack([T[..., 0], -T[..., 2], T[..., 1]], axis=-1)
    elif frame != "gltf": raise ValueError("frame must be 'zup' or 'gltf'")
    return T, np.array(names)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0 if len(sys.argv) > 1 else 2)
    fr = sys.argv[sys.argv.index("--frame") + 1] if "--frame" in sys.argv else "zup"
    T, N = triangles(sys.argv[1], fr)
    P = T.reshape(-1, 3)
    print(f"{sys.argv[1]}: {len(T)} triangles, {len(set(N))} mesh/material groups, frame {fr}")
    if len(P): print("  min", P.min(0).round(3).tolist(), "max", P.max(0).round(3).tolist())

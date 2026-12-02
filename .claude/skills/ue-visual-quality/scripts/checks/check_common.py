"""Shared readers for the clip checks (an mp4 plus per-frame CSVs the game writes). Not a check itself.

A clip is named by its prefix, e.g. <project>/Saved/clips/clip3 (a path ending in .mp4 is accepted too):
  <prefix>.mp4            1920x1080 60 fps; video frame i == track/director frame i (0-based)
  <prefix>_director.csv   kind,frame,name   (event,<f>,<event> | cut,<f>,<shot_id>; back to chase is cut,<f>,chase)
  <prefix>_track.csv      one row per frame, read by header name (extras ignored); see COLS for accepted names
  <prefix>_meta.json      sun, pole, volumes (see shadow_check.py)
UE conventions: cm, X forward / Y right / Z up, pitch up +, yaw from +X toward +Y, FOV horizontal deg.

    python check_common.py --frames-csv <prefix> <out_dir>   writes <out_dir>/frames.csv for check_cam_jumps.py
"""
import csv, json, math, os, sys
import numpy as np

FPS = 60.0
# first matching header wins (case-insensitive)
COLS = {
    "frame": ["frame", "f"],
    "x0": ["car_x0", "subject_x0"], "y0": ["car_y0", "subject_y0"], "x1": ["car_x1", "subject_x1"], "y1": ["car_y1", "subject_y1"],
    "cx": ["cam_x", "cam_pos_x", "camx", "loc_x"], "cy": ["cam_y", "cam_pos_y", "camy", "loc_y"],
    "cz": ["cam_z", "cam_pos_z", "camz", "loc_z"],
    "pitch": ["cam_pitch", "pitch"], "yaw": ["cam_yaw", "yaw"], "roll": ["cam_roll", "roll"],
    "fov": ["cam_fov", "fov"], "focus": ["focus_dist", "focus_distance", "focus", "cam_focus"],
    "exposure": ["exposure", "exposure_ev", "ev", "exposure_bias"],
}


def prefix(p):
    return p[:-4] if p.endswith(".mp4") else p


def read_track(pfx):
    """-> dict key -> np.array (float, nan where empty), only keys present. Rows indexed by frame."""
    path = pfx + "_track.csv"
    if not os.path.exists(path): return {}
    rows = list(csv.DictReader(open(path, newline="")))
    if not rows: return {}
    hdr = {h.strip().lower(): h for h in rows[0].keys() if h}
    out = {}
    for k, names in COLS.items():
        h = next((hdr[n] for n in names if n in hdr), None)
        if h is None: continue
        v = []
        for r in rows:
            try: v.append(float(r[h]))
            except (TypeError, ValueError): v.append(np.nan)
        out[k] = np.array(v)
    if "frame" in out:  # re-index so out[k][frame] is that frame
        fr = out["frame"].astype(int); n = int(fr.max()) + 1
        for k in list(out):
            a = np.full(n, np.nan); a[fr] = out[k]; out[k] = a
    return out


def car_box(tr, f):
    """(x0,y0,x1,y1) ints or None when missing / empty."""
    if "x0" not in tr or f >= len(tr["x0"]): return None
    b = [tr[k][f] for k in ("x0", "y0", "x1", "y1")]
    if any(np.isnan(b)) or b[2] - b[0] < 4 or b[3] - b[1] < 4: return None
    return tuple(int(round(v)) for v in b)


def read_director(pfx):
    """-> (events [(frame,name)], cuts [(frame,shot)]) sorted by frame."""
    ev, cuts = [], []
    path = pfx + "_director.csv"
    if not os.path.exists(path): return ev, cuts
    for r in csv.reader(open(path, newline="")):
        if len(r) < 3 or r[0].strip().lower() not in ("event", "cut"): continue  # skips a header row
        try: f = int(float(r[1]))
        except ValueError: continue
        (ev if r[0].strip().lower() == "event" else cuts).append((f, ",".join(r[2:]).strip()))
    return sorted(ev), sorted(cuts)


def shot_per_frame(cuts, n):
    """List of shot ids per frame; before the first cut the clip is on chase."""
    s = ["chase"] * n
    for i, (f, name) in enumerate(cuts):
        end = cuts[i + 1][0] if i + 1 < len(cuts) else n
        for k in range(max(f, 0), min(end, n)): s[k] = name
    return s


def shot_ranges(cuts, n):
    """[(shot, first, last_inclusive)]"""
    s = shot_per_frame(cuts, n); out = []; a = 0
    for i in range(1, n + 1):
        if i == n or s[i] != s[a]: out.append((s[a], a, i - 1)); a = i
    return out


def frames(pfx, step=1, gray=True, size=None, first=0, last=None):
    """Yields (index, image) from the clip video. size=(w,h) resizes (INTER_AREA)."""
    import cv2
    cap = cv2.VideoCapture(pfx + ".mp4")
    if not cap.isOpened(): raise SystemExit(f"cannot open {pfx}.mp4")
    i = 0
    while True:
        ok = cap.grab()
        if not ok or (last is not None and i > last): break
        if i >= first and (i - first) % step == 0:
            ok, im = cap.retrieve()
            if not ok: break
            if gray: im = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            if size: im = cv2.resize(im, size, interpolation=cv2.INTER_AREA)
            yield i, im
        i += 1
    cap.release()


def frames_any(src, first=0, last=None, step=1):
    """Yields (index, BGR image) from a clip prefix / .mp4 or a folder of images (index = trailing number in the file
    name, else sorted position). Used by look_color.py and rim_ratio.py."""
    import cv2, re
    if not os.path.isdir(src):
        yield from frames(prefix(src), step=step, gray=False, first=first, last=last); return
    fs = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")))
    for pos, f in enumerate(fs):
        m = re.search(r"(\d+)\.\w+$", f); i = int(m.group(1)) if m else pos
        if i < first or (last is not None and i > last) or (i - first) % step: continue
        im = cv2.imread(os.path.join(src, f))
        if im is not None: yield i, im


def frame_range(s):
    """'a-b' -> (a, b) inclusive."""
    a, b = s.split("-"); return int(a), int(b)


def video_len(pfx):
    import cv2
    cap = cv2.VideoCapture(pfx + ".mp4"); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); cap.release(); return n


def cam_basis(pitch, yaw, roll=0.0):
    """UE camera forward, right, up (unit vectors, world)."""
    p, y, r = map(math.radians, (pitch, yaw, roll))
    f = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
    rt = np.array([-math.sin(y), math.cos(y), 0.0])
    up = np.cross(rt, f) * -1.0  # = (-sin p cos y, -sin p sin y, cos p)
    if r:  # UE roll: positive roll turns the right vector downward
        rt, up = rt * math.cos(r) + up * math.sin(r) * -1.0, up * math.cos(r) + rt * math.sin(r)
    return f, rt, up


def project(P, cam, W=1920, H=1080):
    """World points P (...,3) -> pixel (...,2) and depth (...). cam = (pos, pitch, yaw, roll, hfov)."""
    pos, pitch, yaw, roll, fov = cam
    f, rt, up = cam_basis(pitch, yaw, roll)
    d = np.asarray(P, float) - np.asarray(pos, float)
    z = d @ f; k = (W / 2) / math.tan(math.radians(fov) / 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        u = W / 2 + k * (d @ rt) / z; v = H / 2 - k * (d @ up) / z
    return np.stack([u, v], -1), z


def cam_at(tr, f):
    """Camera tuple for frame f from the track, or None."""
    need = ("cx", "cy", "cz", "pitch", "yaw", "fov")
    if any(k not in tr or f >= len(tr[k]) or np.isnan(tr[k][f]) for k in need): return None
    roll = tr["roll"][f] if "roll" in tr and not np.isnan(tr["roll"][f]) else 0.0
    return ((tr["cx"][f], tr["cy"][f], tr["cz"][f]), tr["pitch"][f], tr["yaw"][f], roll, tr["fov"][f])


def result(name, ok, summary, data, out, na=False):
    """Prints the one-line summary and writes the JSON. Returns the exit code (N/A = nothing measurable, exit 0)."""
    st = "N/A" if na and ok else "PASS" if ok else "FAIL"
    print(f"{name} {st} {summary}")
    data = {"check": name, "pass": bool(ok), "status": st, "summary": summary, **data}
    if out:
        json.dump(data, open(out, "w"), indent=1, default=float); print(f"json {out}")
    return 0 if ok else 1


def frames_csv(pfx, out_dir):
    """frames.csv in the format check_cam_jumps.py reads (cam_w = frame width at the focus distance, m)."""
    tr = read_track(pfx); _, cuts = read_director(pfx)
    n = len(tr["cx"]) if "cx" in tr else video_len(pfx)
    shots = shot_per_frame(cuts, n); cutf = {f for f, _ in cuts}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "frames.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["frame", "video_s", "cam_x", "cam_y", "cam_z", "cam_pitch", "cam_yaw", "cam_roll", "cam_fov", "cut", "shot", "cam_w"])
        for i in range(n):
            g = lambda k: ("" if k not in tr or np.isnan(tr[k][i]) else f"{tr[k][i]:.4f}")
            fd = tr["focus"][i] if "focus" in tr else np.nan; fv = tr["fov"][i] if "fov" in tr else np.nan
            cw = "" if np.isnan(fd) or np.isnan(fv) else f"{2 * fd * math.tan(math.radians(fv) / 2) / 100:.3f}"
            # Older camera tracks omit roll and describe a level horizon.
            roll = g("roll") if "roll" in tr else "0"
            w.writerow([i, f"{i / FPS:.4f}", g("cx"), g("cy"), g("cz"), g("pitch"), g("yaw"), roll, g("fov"), 1 if i in cutf and i > 0 else 0, shots[i], cw])


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--frames-csv":
        frames_csv(prefix(sys.argv[2]), sys.argv[3])
    elif "--selftest" in sys.argv:
        cam = ((0, 0, 0), 0.0, 0.0, 0.0, 90.0)
        uv, z = project(np.array([[100, 0, 0], [100, 100, 0], [100, 0, 100]]), cam)
        assert np.allclose(uv, [[960, 540], [1920, 540], [960, -420]]), uv
        cam = ((0, 0, 0), -90.0, 0.0, 0.0, 90.0)  # looking straight down, image up = world +X
        uv, z = project(np.array([[50, 0, -100], [0, 50, -100]]), cam)
        assert np.allclose(uv, [[960, 60], [1440, 540]]), uv
        assert shot_ranges([(10, "a"), (20, "chase")], 30) == [("chase", 0, 9), ("a", 10, 19), ("chase", 20, 29)]
        print("check_common PASS selftest")
    else:
        print(__doc__)

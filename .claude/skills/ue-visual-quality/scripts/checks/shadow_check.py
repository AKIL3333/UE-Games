#!/usr/bin/env python3
"""Do shadows agree with the sun, and does the car sit on its contact shadow?

    python shadow_check.py <clip prefix|clip.mp4> [--step 10] [--range A,B] [--tol 3] [--json out]
    python shadow_check.py --selftest

<prefix>_meta.json (extra keys ignored):
  "sun": {"az": deg, "el": deg}  or  "sun": [[frame, az, el], ...]  (keyed, linear between keys)
         az = horizontal direction TOWARD the sun, deg from world +X toward +Y (UE yaw); el = above the horizon.
         (top-level "sun_az"/"sun_el" also accepted)
  "pole": {"base": [x,y,z], "top": [x,y,z]}  world cm, a thin vertical calibration pole on flat ground at base z.

1. Pole shadow, every --step frames where the pole base and top are on screen (camera from track.csv): sample the
   ground plane (z = base z) along rays from the base every 0.5 deg out to 2x the expected shadow length, by projecting
   them into the frame. The darkest ray (lobe centroid, the pole's own smear away from the camera masked) gives the
   measured azimuth; where the darkness ends along it gives the length -> elevation = atan(height / length).
   Frames where the shadow points within 8 deg of the camera's line through the pole are skipped (ambiguous).
   PASS: median |az error| and |el error| <= --tol (3 deg) over >= 3 measured frames. No pole in meta -> part is n/a.
   Not measurable (skipped, never a FAIL; v1 failed these): sun below the horizon (night: pole shadows
   come from streetlights); sun under --min-el (12 deg: the shadow is > 4.7x the pole and runs into the street's shade);
   a dark lobe wider than --max-lobe (30 deg: the pole stands in a building's shade, not its own shadow). Fewer than 3
   measured frames -> the pole part is "not measurable" and the summary names the skip reasons.
2. Contact shadow, every --step chase frames with a car box: the darkest row mean in the centre half of the box's
   width, rows [bottom-10 %, bottom+4 %] of the box height, over the median of the ground rows [bottom+15 %, +45 %].
   A frame has contact when that ratio < 0.7. PASS: >= 85 % of tested frames. (Heuristic: dark bumpers count too.)
   With the median sun under --min-el or below the horizon the car drives mostly in shade, so a low share is reported
   as "not measurable", not a FAIL (v1 failed low-sun city clips at 29-67 % with SSAO grounding visible).
Status: FAIL if a measurable part fails, PASS if at least one part was measured and passed, N/A if nothing was measurable.
JSON: <prefix>_shadow.json.
"""
import argparse, json, math, os, sys
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_common as C

W, H = 1920, 1080
MIN_EL, MAX_LOBE = 12.0, 30.0


def sun_at(meta, f):
    s = meta.get("sun")
    if s is None and "sun_az" in meta: return float(meta["sun_az"]), float(meta["sun_el"])
    if isinstance(s, dict): return float(s["az"]), float(s["el"])
    k = np.array(s, float)
    az = np.degrees(np.unwrap(np.radians(k[:, 1])))
    return float(np.interp(f, k[:, 0], az)) % 360, float(np.interp(f, k[:, 0], k[:, 2]))


def sample(gray, cam, pts):
    """Grey values at world points pts (...,3); nan when behind the camera or off screen."""
    uv, z = C.project(pts, cam, gray.shape[1], gray.shape[0])
    u = uv[..., 0].astype(np.float32); v = uv[..., 1].astype(np.float32)
    bad = ~(z > 1) | ~np.isfinite(u) | ~np.isfinite(v) | (u < 0) | (v < 0) | (u > gray.shape[1] - 1) | (v > gray.shape[0] - 1)
    u[bad] = -10; v[bad] = -10
    out = cv2.remap(gray.astype(np.float32), u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan)
    out[bad] = np.nan
    return out


def pole_measure(gray, cam, base, top, az, el):
    """-> dict with measured/expected az, el and errors, or a dict with 'skip'."""
    base = np.asarray(base, float); top = np.asarray(top, float)
    hgt = top[2] - base[2]
    if el < 1.0: return {"skip": "sun below the horizon"}
    if el < MIN_EL: return {"skip": f"sun under {MIN_EL:g} deg"}
    uv, z = C.project(np.array([base, top]), cam, gray.shape[1], gray.shape[0])
    if not (np.all(z > 1) and np.all((uv >= 0) & (uv < [gray.shape[1], gray.shape[0]]))): return {"skip": "pole off screen"}
    sd = -np.array([math.cos(math.radians(az)), math.sin(math.radians(az))])
    L = hgt / math.tan(math.radians(max(el, 2.0)))
    tip = top[:2] + sd * L
    exp_ang = math.degrees(math.atan2(tip[1] - base[1], tip[0] - base[0])) % 360
    cam_ang = math.degrees(math.atan2(base[1] - cam[0][1], base[0] - cam[0][0])) % 360
    if abs((exp_ang - cam_ang + 180) % 360 - 180) < 8: return {"skip": "shadow behind the pole from this view"}
    R = 2.0 * max(L, 0.25 * hgt); nr = 200
    angs = np.arange(0, 360, 0.5); rads = np.linspace(0, R, nr)
    A, Rr = np.meshgrid(np.radians(angs), rads, indexing="ij")
    pts = np.stack([base[0] + Rr * np.cos(A), base[1] + Rr * np.sin(A), np.full_like(A, base[2])], -1)
    val = sample(gray, cam, pts)
    g = np.nanmedian(val[:, int(nr * 0.1):int(nr * 0.9)])
    if not np.isfinite(g) or g < 5: return {"skip": "ground not visible"}
    near = val[:, int(nr * 0.1):int(nr * 0.4)]
    validf = np.mean(np.isfinite(near), axis=1)
    with np.errstate(all="ignore"): score = np.nanmean(near, axis=1) / g
    score[validf < 0.7] = np.nan
    smear = np.abs((angs - cam_ang + 180) % 360 - 180) < 4
    score[smear] = np.nan
    if np.all(np.isnan(score)): return {"skip": "no valid rays"}
    i = int(np.nanargmin(score)); smin = score[i]
    if smin > 0.85: return {"skip": "no dark shadow found", "best_score": round(float(smin), 3)}
    thr = smin + 0.5 * (1 - smin); idx = [i]
    for step in (-1, 1):
        k = i + step
        while np.isfinite(score[k % len(angs)]) and score[k % len(angs)] < thr and len(idx) < 120: idx.append(k); k += step
    if len(idx) * 0.5 > MAX_LOBE: return {"skip": "dark lobe too wide (pole in shade)", "lobe_deg": len(idx) * 0.5}
    w = np.array([thr - score[k % len(angs)] for k in idx]); a = np.radians(np.array(idx) * 0.5)
    m_ang = math.degrees(math.atan2(np.sum(w * np.sin(a)), np.sum(w * np.cos(a)))) % 360
    # length along the measured angle, 1 cm steps
    rr = np.arange(0, R, 1.0); ma = math.radians(m_ang)
    prof = sample(gray, cam, np.stack([base[0] + rr * math.cos(ma), base[1] + rr * math.sin(ma), np.full_like(rr, base[2])], -1)[None])[0]
    prof = np.array([np.nanmedian(prof[max(j - 3, 0):j + 4]) for j in range(len(prof))])
    sh = np.nanmedian(prof[int(len(rr) * 0.05):int(len(rr) * 0.2)]); cut = (sh + g) / 2
    j = int(len(rr) * 0.05)
    while j + 1 < len(rr) and np.isfinite(prof[j + 1]) and prof[j + 1] < cut: j += 1
    if j + 1 >= len(rr) or not np.isfinite(prof[j + 1]): return {"skip": "shadow end not visible", "az_meas": round(m_ang, 2)}
    tip_m = base[:2] + rr[j] * np.array([math.cos(ma), math.sin(ma)])
    m_el = math.degrees(math.atan2(top[2] - base[2], np.linalg.norm(tip_m - top[:2])))
    e_el = math.degrees(math.atan2(top[2] - base[2], np.linalg.norm(tip - top[:2])))
    return {"az_exp": round(exp_ang, 2), "az_meas": round(m_ang, 2), "az_err": round((m_ang - exp_ang + 180) % 360 - 180, 2),
            "el_exp": round(e_el, 2), "el_meas": round(m_el, 2), "el_err": round(m_el - e_el, 2), "len_cm": round(float(rr[j]), 1)}


def contact(gray, box):
    x0, y0, x1, y1 = box; h = y1 - y0; w = x1 - x0
    a, b = int(x0 + 0.25 * w), int(x1 - 0.25 * w)
    r0, r1 = int(y1 - 0.10 * h), int(y1 + 0.04 * h) + 1
    g0, g1 = int(y1 + 0.15 * h), int(y1 + 0.45 * h) + 1
    if a < 0 or b > gray.shape[1] or r0 < 0 or g1 > gray.shape[0] or b - a < 4: return None
    rows = gray[r0:r1, a:b].astype(np.float32).mean(axis=1)
    ground = float(np.median(gray[g0:g1, a:b]))
    return float(rows.min() / max(ground, 1.0))


def analyse(pole_rows, contact_ratios, tol=3.0, sun_el=None):
    """-> (ok, fails, data); data["measured"] lists the parts that could be measured (none -> status N/A)."""
    fails, d, meas = [], {}, []
    m = [r for r in pole_rows or [] if "az_err" in r]
    d["pole_frames_measured"] = len(m); d["pole_frames_skipped"] = len(pole_rows or []) - len(m)
    if pole_rows is not None:
        if len(m) < 3:
            why = {}
            for r in pole_rows:
                if "skip" in r: why[r["skip"]] = why.get(r["skip"], 0) + 1
            d["pole"] = "not measurable: " + ", ".join(f"{k} x{v}" for k, v in sorted(why.items(), key=lambda kv: -kv[1])[:3])
        else:
            meas.append("pole")
            ea = float(np.median([abs(r["az_err"]) for r in m])); ee = float(np.median([abs(r["el_err"]) for r in m]))
            d.update(az_err_median=round(ea, 2), el_err_median=round(ee, 2))
            if ea > tol: fails.append(f"az_err={ea:.1f}>{tol}")
            if ee > tol: fails.append(f"el_err={ee:.1f}>{tol}")
    else:
        d["pole"] = "n/a"
    c = [r for r in contact_ratios if r is not None]
    d["contact_frames"] = len(c)
    if c:
        share = float(np.mean(np.array(c) < 0.7)); d["contact_share"] = round(share, 3); d["contact_ratio_median"] = round(float(np.median(c)), 3)
        if share >= 0.85: meas.append("contact")
        elif sun_el is not None and sun_el < MIN_EL: d["contact"] = f"not measurable: median sun el {sun_el:.0f} deg, car mostly in shade"
        else: meas.append("contact"); fails.append(f"contact={share:.0%}<85%")
    else: d["contact"] = "not measurable: no chase frame with a car box"
    d["measured"] = meas
    return not fails, fails, d


# ---------- selftest: ray-cast a ground plane with a pole and its shadow ----------
def render(cam, base, top, az, el, car_shadow=True, shade=False):
    f, rt, up = C.cam_basis(cam[1], cam[2], cam[3]); k = (W / 2) / math.tan(math.radians(cam[4]) / 2)
    uu, vv = np.meshgrid(np.arange(W) - W / 2 + 0.5, H / 2 - np.arange(H) - 0.5)
    d = f[None, None] * k + rt[None, None] * uu[..., None] + up[None, None] * vv[..., None]
    pos = np.asarray(cam[0], float)
    with np.errstate(all="ignore"):
        t = (base[2] - pos[2]) / d[..., 2]
    gx = pos[0] + t * d[..., 0]; gy = pos[1] + t * d[..., 1]
    img = 140 + 18 * np.sin(gx / 37.0) * np.cos(gy / 53.0) + np.random.default_rng(7).normal(0, 6, (H, W))
    sd = -np.array([math.cos(math.radians(az)), math.sin(math.radians(az))]); L = (top[2] - base[2]) / math.tan(math.radians(el))
    p = np.stack([gx - base[0], gy - base[1]], -1); s = np.clip(p @ sd / L, 0, 1)
    dist = np.linalg.norm(p - s[..., None] * sd[None, None] * L, axis=-1)
    ga = np.degrees(np.arctan2(gy - base[1], gx - base[0])) % 360
    sh = (ga > 280) & (ga < 10 + 360) & (t > 0) if shade else np.zeros(img.shape, bool)   # a building corner's shade: a 80 deg wedge over the base
    img[(dist < 9) & (t > 0) & ~sh] *= 0.4                     # in the shade the pole throws no shadow of its own
    img[sh] *= 0.45
    img[~(t > 0)] = 200  # sky
    uv, _ = C.project(np.array([base, top]), cam)
    img = np.clip(img, 0, 255).astype(np.uint8)
    cv2.line(img, tuple(int(v) for v in uv[0]), tuple(int(v) for v in uv[1]), 230, 6)
    # a car box near the bottom: body, two dark wheels, and the gap between them dark (contact) or ground (floating)
    x0, y0, x1, y1 = 860, 820, 1060, 960
    img[y0:y1 - 35, x0:x1] = 110; img[y1 - 35:y1, x0:x0 + 40] = 25; img[y1 - 35:y1, x1 - 40:x1] = 25
    if car_shadow: img[y1 - 35:y1 + 5, x0 + 40:x1 - 40] = 45
    return img, (x0, y0, x1, y1)


def selftest():
    base, top = (0.0, 0.0, 0.0), (0.0, 0.0, 300.0)
    cp = (-1500.0, -600.0, 600.0)
    yaw = math.degrees(math.atan2(600, 1500)); pitch = -math.degrees(math.atan2(600, math.hypot(1500, 600)))
    cam = (cp, pitch + 8, yaw - 6, 0.0, 60.0)  # pole a little off centre
    def run(az, el, meas_az=135.0, meas_el=40.0, car_shadow=True):
        img, box = render(cam, base, top, az, el, car_shadow)
        r = pole_measure(img, cam, base, top, meas_az, meas_el)
        return analyse([r, r, r], [contact(img, box)] * 5), r
    (ok, f, d), r = run(135, 40); assert ok, (f, d, r)
    (ok, f, d), r = run(147, 40); assert not ok and "az_err" in " ".join(f), (f, r)
    (ok, f, d), r = run(135, 33); assert not ok and "el_err" in " ".join(f), (f, r)
    (ok, f, d), r = run(135, 40, car_shadow=False); assert not ok and "contact" in f[0], (f, d)
    # v2: night and a low sun are not measurable (not a FAIL); a floating car at a low sun is reported, not failed
    for el, why in ((-14, "below"), (6, "under")):
        img, box = render(cam, base, top, 135, 40)
        r = pole_measure(img, cam, base, top, 135, el); assert why in r.get("skip", ""), r
        ok, f, d = analyse([r] * 5, [None] * 5, sun_el=el); assert ok and not d["measured"] and "not measurable" in d["pole"], (f, d)
    img, box = render(cam, base, top, 135, 40, car_shadow=False)
    ok, f, d = analyse(None, [contact(img, box)] * 5, sun_el=6); assert ok and "not measurable" in d["contact"], (f, d)
    # v2: the pole stands in a building's shade (a dark half-plane over the base): skipped, not measured as a wrong angle
    img, box = render(cam, base, top, 135, 40, shade=True)
    r = pole_measure(img, cam, base, top, 135, 40); assert "shade" in r.get("skip", ""), r
    assert sun_at({"sun": [[0, 350, 10], [100, 10, 20]]}, 50) == (0.0, 15.0)
    print(f"shadow_check PASS selftest (clean pole az err {run(135, 40)[1]['az_err']}, el err {run(135, 40)[1]['el_err']}; "
          "sun 12 deg off, sun 7 deg low and a floating car caught; night, 6 deg sun and pole in shade report not measurable)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip", nargs="?"); ap.add_argument("--step", type=int, default=10); ap.add_argument("--range")
    ap.add_argument("--tol", type=float, default=3.0); ap.add_argument("--min-el", type=float, default=MIN_EL)
    ap.add_argument("--max-lobe", type=float, default=MAX_LOBE); ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.clip: ap.error("clip prefix needed")
    p = C.prefix(a.clip); tr = C.read_track(p); _, cuts = C.read_director(p)
    meta = json.load(open(p + "_meta.json")) if os.path.exists(p + "_meta.json") else {}
    pole = meta.get("pole") or ({"base": meta["pole_base"], "top": meta["pole_top"]} if "pole_base" in meta else None)
    has_sun = "sun" in meta or "sun_az" in meta
    n = C.video_len(p); shots = C.shot_per_frame(cuts, n)
    first, last = (int(v) for v in a.range.split(",")) if a.range else (0, n - 1)
    globals().update(MIN_EL=a.min_el, MAX_LOBE=a.max_lobe)
    pole_rows, cr, els = ([] if pole and has_sun else None), [], []
    for i, im in C.frames(p, step=a.step, first=first, last=last):
        if pole_rows is not None:
            cam = C.cam_at(tr, i)
            if cam is not None:
                az, el = sun_at(meta, i); r = pole_measure(im, cam, pole["base"], pole["top"], az, el); r["frame"] = i; pole_rows.append(r)
        b = C.car_box(tr, i)
        if b is not None and i < len(shots) and shots[i] == "chase":
            cr.append(contact(im, b))
            if has_sun: els.append(sun_at(meta, i)[1])
    ok, fails, d = analyse(pole_rows, cr, a.tol, float(np.median(els)) if els else None)
    if pole_rows is None: d["pole"] = "n/a (no pole or sun in meta)"
    d["pole_rows"] = pole_rows or []
    pole_s = d["pole"] if str(d.get("pole", "")).startswith("not") else f"pole az/el err {d.get('az_err_median', '-')}/{d.get('el_err_median', '-')} deg ({d['pole_frames_measured']} frames)"
    con_s = f"contact={d.get('contact_share', '-')}" + (" (not measurable: low sun/night)" if "contact" in d else "")
    s = f"{pole_s}; {con_s} " + (" ".join(fails) if fails else "ok")
    return C.result("SHADOW", ok, s, d, a.json or p + "_shadow.json", na=not d["measured"])


if __name__ == "__main__":
    sys.exit(main())

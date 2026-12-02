"""One game's content build: textures, every material from basic expression nodes (no engine materials, functions or textures), one instance per
kit slot (/Game/Materials/MI_<slot>) from every kit's materials.json (plus per-lot colour and atlas-cell variants), the static kits (trike,
houses, props, world), the skinned cast, UI textures, audio, and the map.   Safe to rerun.
    BC_STAGE=level,textures,materials,kits,chars,audio,ui Tools/ue.sh cmd "$PWD/Tools/unreal/build_assets.py"
Masters: M_Char (lit toon surface: UV / atlas cell / triplanar texture x tint or stripes, vertex masks for blush, coat and crust, AO, rim),
M_CharTwoSided and M_Foliage (two-sided, wind sway by vertex G), M_Glow, M_Terrain, M_Sea, M_Cloud, M_Sky, M_Ring / M_Fx / M_Steam (C++
effects), M_ToonPost (a gentle two-band step). MPC_BC: Wind, Speed, Battery, SeaTime."""
import unreal, os, sys, json, glob, traceback
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()).rstrip("/")
sys.path[:0] = [os.path.join(ROOT, "Tools"), os.path.join(ROOT, "Tools/unreal")]
import glbcheck
from bcmat import *
RAW = os.path.join(ROOT, "RawAssets"); GEN = os.path.join(RAW, "generated"); TEXD = os.path.join(GEN, "tex"); ENG = os.path.join(GEN, "base", "tex")
ONLY = os.environ.get("BC_STAGE", "level,textures,materials,kits,chars,audio,ui").split(",")
MPC_PATH = "/Game/Materials/MPC_BC"; MAP = "/Game/Maps/L_Veranda"
STAMPS_FILE = os.path.join(ROOT, "Saved/import_stamps.json"); STAMPS = json.load(open(STAMPS_FILE)) if os.path.exists(STAMPS_FILE) else {}
REPORT = {"missing_slots": {}, "uv_fail": [], "tex_missing": [], "meshes": 0, "skel": []}


def stamp_changed(key, src):
    s = os.path.getmtime(src)
    if STAMPS.get(key) == s: return False
    STAMPS[key] = s; os.makedirs(os.path.dirname(STAMPS_FILE), exist_ok=True); json.dump(STAMPS, open(STAMPS_FILE, "w")); return True


def lin(h):
    if isinstance(h, (list, tuple)): return tuple(h[:3])
    return tuple(((int(h[i:i + 2], 16) / 255.0) ** 2.2) for i in (1, 3, 5))


# ------------------------------------------------------------------ textures
def import_tex(src, folder, name, kind):
    path = f"{folder}/{name}"; t = ensure(path)
    if not src or not os.path.exists(src): log("TEX_MISSING", src); REPORT["tex_missing"].append(str(src)); return t
    if stamp_changed(path, src) or not t:
        task = unreal.AssetImportTask(); task.filename = src; task.destination_path = folder; task.destination_name = name; task.automated = True; task.save = False; task.replace_existing = True
        at.import_asset_tasks([task]); t = ensure(path)
    if not t: log("TEX_FAILED", src); return None
    S = lambda k, v: t.set_editor_property(k, v)
    S("virtual_texture_streaming", False)
    if kind == "color": S("srgb", True); S("compression_settings", TC.TC_DEFAULT)
    elif kind == "normal": S("srgb", False); S("compression_settings", TC.TC_NORMALMAP); S("flip_green_channel", False)
    elif kind == "mask": S("srgb", False); S("compression_settings", TC.TC_MASKS)
    elif kind == "ui": S("srgb", True); S("compression_settings", TC.TC_EDITOR_ICON); S("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS); S("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI); S("never_stream", True)
    if any(k in name for k in ("Sign", "Chalk", "Window", "Display")): S("never_stream", True)
    try: unreal.BCDevTools.reset_texture_import_record(t, os.path.relpath(src, ROOT))
    except Exception as e: log("SCRUB_SKIP", name, str(e)[:60])
    eal.save_asset(path, only_if_is_dirty=False); return t


TX = {}
def textures():
    for nm, kind in (("T_White", "mask"), ("T_Black", "mask"), ("T_FlatNormal", "normal"), ("T_Noise", "mask")): TX[nm] = import_tex(os.path.join(ENG, nm + ".png"), "/Game/Textures/Base", nm, kind)
    TX["T_WhiteC"] = import_tex(os.path.join(ENG, "T_White.png"), "/Game/Textures/Base", "T_WhiteC", "color")
    for f in sorted(glob.glob(os.path.join(TEXD, "*.png"))):
        nm = os.path.basename(f)[:-4]
        kind = "normal" if nm.endswith("_N") else "mask" if (nm.endswith("_R") or nm.endswith("_M") or nm in ("T_EarthClouds",)) else "color"
        TX[nm] = import_tex(f, "/Game/Textures/Kit", nm, kind)
    log("textures", len(TX))


def T(n): return TX.get(n) or ensure(f"/Game/Textures/Kit/{n}") or ensure(f"/Game/Textures/Base/{n}")


# ------------------------------------------------------------------ the parameter collection
def mpc():
    c = ensure(MPC_PATH) or at.create_asset("MPC_BC", "/Game/Materials", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    for n, v in (("Wind", 0.5), ("Gust", 0.0), ("WaterTime", 0.0), ("Battery", 1.0)): unreal.BCDevTools.ensure_collection_scalar(c, n, v)
    eal.save_loaded_asset(c, False); return c


def cparam(g, name): return g.e(unreal.MaterialExpressionCollectionParameter, collection=unreal.load_asset(MPC_PATH), parameter_name=name)


def fresnel(g, pw=3.0):
    return g.pw(g.one_minus(g.ndotv()), pw)


# ------------------------------------------------------------------ masters
def sample_tex(g, pname, deftex, sampler, mode_uv, tri):
    """a texture parameter sampled by mesh UV (UVTile, or one cell of a 4 x 2 atlas) or triplanar in pre-skinned local space (TileM metres)"""
    s_uv = g.tex(pname, deftex, sampler, mode_uv)
    # pre-skinned position and normal exist in the vertex shader only: carried to the pixel shader through vertex interpolators
    vp = g.e(unreal.MaterialExpressionVertexInterpolator); g.c(g.e(unreal.MaterialExpressionPreSkinnedPosition), "", vp, "")
    vn = g.e(unreal.MaterialExpressionVertexInterpolator); g.c(g.e(unreal.MaterialExpressionPreSkinnedNormal), "", vn, "")
    P = g.div(vp, g.mul(g.scalar("TileM", 0.1), 100.0)); N = vn
    w = g.pw(g.absv(N), 4.0); w = g.div(w, g.mx(g.dot(w, g.c3((1, 1, 1))), 0.0001))
    sx = g.tex(pname, deftex, sampler, g.mask(P, g=True, b=True)); sy = g.tex(pname, deftex, sampler, g.mask(P, r=True, b=True)); sz = g.tex(pname, deftex, sampler, g.mask(P, r=True, g=True))
    tp = g.add(g.add(g.mul(sx, g.mask(w, r=True), "RGB"), g.mul(sy, g.mask(w, g=True), "RGB")), g.mul(sz, g.mask(w, b=True), "RGB"))
    return g.switch("Triplanar", tp, g.mask(s_uv, r=True, g=True, b=True, ao="RGB"))


def char_body(g, sway=False):
    """the lit toon surface every kit uses: texture (UV, atlas cell or triplanar) x tint, or stripes (white | tint by the texture), vertex
    masks B (patch: blush, coat patches, the browned crown) and G (tan points), AO in vertex R, a soft rim, emissive"""
    uv0 = g.mul(g.uv(0), g.scalar("UVTile", 1.0)); cell = g.scalar("Cell", 0.0)
    cx = g.e(unreal.MaterialExpressionFmod); g.c(cell, "", cx, "A"); g.c(g.const(4.0), "", cx, "B"); cy = g.e(unreal.MaterialExpressionFloor); g.c(g.mul(cell, 0.25), "", cy, "")
    auv = g.div(g.add(g.frac(g.uv(0)), g.app(cx, cy)), g.c2(4.0, 2.0))
    uvm = g.switch("Atlas", auv, uv0)
    base = sample_tex(g, "BaseTex", T("T_WhiteC"), ST.SAMPLERTYPE_COLOR, uvm, True)
    nor = sample_tex(g, "NormalTex", T("T_FlatNormal"), ST.SAMPLERTYPE_NORMAL, uvm, True)
    vc = g.vcol(); ao = g.lerp(1.0, g.mask(vc, r=True), g.scalar("AO", 1.0)); tint = g.vec("Tint", (1, 1, 1))
    col = g.switch("Stripes", g.lerp(g.c3((1.0, 0.98, 0.95)), tint, g.mask(base, r=True)), g.mul(base, tint))
    col = g.lerp(col, g.vec("PatchColor", (1, 0.6, 0.6)), g.mul(g.pw(g.sat(g.mask(vc, b=True)), g.scalar("PatchPow", 1.0)), g.scalar("PatchAmt", 0.0)))
    col = g.lerp(col, g.vec("TanColor", (0.8, 0.5, 0.3)), g.mul(g.mask(vc, g=True), g.scalar("TanAmt", 0.0)))
    col = g.mul(g.mul(col, g.scalar("Gain", 1.0)), ao)
    g.out(col, "", MP.MP_BASE_COLOR); g.out(g.scalar("Rough", 0.6), "", MP.MP_ROUGHNESS)
    g.out(g.lerp(g.c3((0, 0, 1)), nor, g.scalar("NormalStrength", 1.0)), "", MP.MP_NORMAL)
    g.out(g.scalar("Metallic", 0.0), "", MP.MP_METALLIC); g.out(g.scalar("Specular", 0.5), "", MP.MP_SPECULAR); g.out(ao, "", MP.MP_AMBIENT_OCCLUSION)
    rim = g.mul(g.mul(g.vec("RimColor", (1, 0.92, 0.85)), g.scalar("RimGain", 0.0)), fresnel(g, 2.6))
    em = g.add(g.add(g.mul(g.vec("EmissiveColor", (0, 0, 0)), g.scalar("EmissiveGain", 0.0)), g.mul(col, g.scalar("EmissiveTexGain", 0.0))), rim)
    g.out(em, "", MP.MP_EMISSIVE_COLOR)
    if sway:
        # wind sway in world space, weighted by vertex G (leaf tips, hanging flowers, cloth edges)
        wp = g.wpos(); ph = g.add(g.mul(g.time(), g.scalar("SwayFreq", 1.6)), g.mul(g.add(g.mask(wp, r=True), g.mask(wp, g=True)), 0.004))
        amp = g.mul(g.mul(g.mask(vc, g=True), g.scalar("SwayAmp", 3.0)), g.add(0.4, cparam(g, "Wind")))
        off = g.app(g.app(g.mul(g.sin(ph), amp), g.mul(g.cos(g.mul(ph, 0.8)), g.mul(amp, 0.6))), g.const(0.0))
        g.out(off, "", MP.MP_WORLD_POSITION_OFFSET)


def materials():
    mpc()
    for nm, two, sway in (("M_Char", False, False), ("M_CharTwoSided", True, True), ("M_Foliage", True, True)):
        m = new_material(f"/Game/Materials/{nm}"); setup(m, two_sided=two); g = G(m); char_body(g, sway=sway); g.done(); log("MAT", nm)

    # M_Bunting: the C++ flags: lit, two-sided, their colour from the vertex colour
    m = new_material("/Game/Materials/M_Bunting"); setup(m, two_sided=True); g = G(m); vc = g.vcol()
    g.out(g.mask(vc, r=True, g=True, b=True), "", MP.MP_BASE_COLOR); g.out(g.const(0.8), "", MP.MP_ROUGHNESS); g.out(g.const(0.3), "", MP.MP_SPECULAR)
    g.out(g.mul(g.mask(vc, r=True, g=True, b=True), 0.08), "", MP.MP_EMISSIVE_COLOR); g.done(); log("MAT M_Bunting")
    # M_Glow: unlit emissive, a brighter core toward the lens and a deeper rim (so it never reads flat)
    m = new_material("/Game/Materials/M_Glow"); setup(m, shading=MSM.MSM_UNLIT); g = G(m)
    c = g.vec("EmissiveColor", (1, 0.8, 0.4)); core = g.pw(g.ndotv(), 1.5)
    gt = g.tex("BaseTex", T("T_WhiteC"), ST.SAMPLERTYPE_COLOR, g.mul(g.uv(0), g.scalar("UVTile", 1.0)))
    c = g.mul(c, g.lerp(1.0, gt, g.scalar("TexAmt", 1.0), alo="", bo="RGB"))
    col = g.lerp(g.mul(c, 0.55), g.add(c, g.mul(c, 0.35)), core)
    pulse = g.lerp(1.0, g.add(0.25, g.mul(cparam(g, "Battery"), 0.9)), g.scalar("UseBattery", 0.0))
    g.out(g.mul(g.mul(col, g.scalar("EmissiveGain", 2.0)), pulse), "", MP.MP_EMISSIVE_COLOR); g.done(); log("MAT M_Glow")

    # M_FoliageMasked: maple leaves (single-leaf cards from the atlas): alpha-tested, two-sided foliage shading (leaves glow when a
    # lantern or the moon is behind them), wind sway by vertex G and a gust that the game drives (MPC Gust)
    m = new_material("/Game/Materials/M_FoliageMasked"); setup(m, blend=BM.BLEND_MASKED, shading=MSM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, clip=0.42, dither=True); g = G(m)
    uvl = g.mul(g.uv(0), g.scalar("UVTile", 1.0)); bt = g.tex("BaseTex", T("T_WhiteC"), ST.SAMPLERTYPE_COLOR, uvl); vc = g.vcol()
    ao = g.lerp(1.0, g.mask(vc, r=True), g.scalar("AO", 1.0)); col = g.mul(g.mul(g.mul(bt, g.vec("Tint", (1, 1, 1)), "RGB"), g.scalar("Gain", 1.0)), ao)
    g.out(col, "", MP.MP_BASE_COLOR); g.out(g.scalar("Rough", 0.65), "", MP.MP_ROUGHNESS); g.out(g.scalar("Specular", 0.35), "", MP.MP_SPECULAR)
    g.out(g.tex("NormalTex", T("T_FlatNormal"), ST.SAMPLERTYPE_NORMAL, uvl), "RGB", MP.MP_NORMAL)
    g.out(bt, "A", MP.MP_OPACITY_MASK); g.out(g.mul(col, g.scalar("Subsurface", 0.75)), "", MP.MP_SUBSURFACE_COLOR)
    wp = g.wpos(); ph = g.add(g.mul(g.time(), g.scalar("SwayFreq", 1.3)), g.mul(g.add(g.mask(wp, r=True), g.mask(wp, g=True)), 0.006))
    amp = g.mul(g.mul(g.mask(vc, g=True), g.scalar("SwayAmp", 3.0)), g.add(g.add(0.35, cparam(g, "Wind")), g.mul(cparam(g, "Gust"), 2.5)))
    off = g.app(g.app(g.mul(g.sin(ph), amp), g.mul(g.cos(g.mul(ph, 0.8)), g.mul(amp, 0.6))), g.mul(g.sin(g.mul(ph, 1.7)), g.mul(amp, 0.25)))
    g.out(off, "", MP.MP_WORLD_POSITION_OFFSET); g.done(); log("MAT M_FoliageMasked")

    # M_Fuzz: the felt and plush halo: shells pushed off the body, alpha-tested by high-contrast fibres (triplanar in the mesh's own
    # space, so the fibres stay put as the body moves), thinner on the outer shell (Cut), dithered for TSR, faded out with distance
    # (sub-pixel fibres far away would shimmer) and at grazing angles less than at the silhouette
    m = new_material("/Game/Materials/M_Fuzz"); setup(m, blend=BM.BLEND_MASKED, two_sided=False, clip=0.5, dither=True); g = G(m)
    fb = sample_tex(g, "BaseTex", T("T_WhiteC"), ST.SAMPLERTYPE_COLOR, g.uv(0), True); fr = g.mask(fb, r=True)
    near = g.sat(g.div(g.sub(g.scalar("FadeFar", 900.0), g.cam_dist()), g.scalar("FadeRange", 350.0)))
    op = g.mul(g.sat(g.mul(g.sub(fr, g.scalar("Cut", 0.55)), 6.0)), near)
    g.out(g.add(op, 0.0), "", MP.MP_OPACITY_MASK)
    tint = g.vec("Tint", (1, 1, 1)); g.out(g.mul(tint, g.add(0.85, g.mul(fr, 0.25))), "", MP.MP_BASE_COLOR)
    g.out(g.const(0.95), "", MP.MP_ROUGHNESS); g.out(g.const(0.25), "", MP.MP_SPECULAR)
    g.out(g.mul(g.mul(g.vec("RimColor", (1, 0.9, 0.85)), g.scalar("RimGain", 0.18)), fresnel(g, 2.2)), "", MP.MP_EMISSIVE_COLOR)
    g.done(); log("MAT M_Fuzz")

    # M_Terrain: felt grass / stone (vertex G: steep and the river bed) / the path (vertex B), UV0 in metres
    m = new_material("/Game/Materials/M_Terrain"); setup(m); g = G(m); vc = g.vcol(); uv = g.uv(0)
    gr = g.tex("GrassTex", T("T_Ground"), ST.SAMPLERTYPE_COLOR, g.div(uv, g.scalar("TileGrass", 3.0))); grn = g.tex("GrassN", T("T_Ground_N"), ST.SAMPLERTYPE_NORMAL, g.div(uv, g.scalar("TileGrass", 3.0)))
    gb = g.tex("GrassTex", T("T_Ground"), ST.SAMPLERTYPE_COLOR, g.div(uv, 31.0))
    rk = g.tex("RockTex", T("T_RockMoss"), ST.SAMPLERTYPE_COLOR, g.div(uv, g.scalar("TileRock", 4.0))); rkn = g.tex("RockN", T("T_RockMoss_N"), ST.SAMPLERTYPE_NORMAL, g.div(uv, g.scalar("TileRock", 4.0)))
    sd = g.tex("SandTex", T("T_Gravel"), ST.SAMPLERTYPE_COLOR, g.div(uv, 2.5)); sdn = g.tex("SandN", T("T_Gravel_N"), ST.SAMPLERTYPE_NORMAL, g.div(uv, 2.5))
    big = g.tex("NoiseTex", T("T_Noise"), ST.SAMPLERTYPE_MASKS, g.div(uv, 23.0))
    grass = g.mul(g.mul(gr, g.add(0.72, g.mul(gb, 0.45, "R")), "RGB"), g.lerp(g.vec("GrassTint", (1, 1, 1)), g.vec("GrassTint2", (1, 1, 1)), g.mask(big, r=True)))
    col = g.lerp(grass, g.mul(rk, g.vec("RockTint", (1, 1, 1)), "RGB"), g.mask(vc, g=True)); col = g.lerp(col, g.mul(sd, g.vec("SandTint", (1, 1, 1)), "RGB"), g.mask(vc, b=True))
    g.out(g.mul(col, g.mask(vc, r=True)), "", MP.MP_BASE_COLOR); g.out(g.lerp(g.lerp(grn, rkn, g.mask(vc, g=True)), sdn, g.mask(vc, b=True)), "", MP.MP_NORMAL)
    g.out(g.scalar("Rough", 0.95), "", MP.MP_ROUGHNESS); g.out(g.scalar("Specular", 0.2), "", MP.MP_SPECULAR)
    rim = g.mul(g.mul(g.vec("RimColor", (0.9, 1.0, 0.7)), g.scalar("RimGain", 0.06)), fresnel(g, 3.0)); g.out(g.mul(rim, g.one_minus(g.mask(vc, g=True))), "", MP.MP_EMISSIVE_COLOR)
    g.done(); log("MAT M_Terrain")

    # M_Water: the river at dusk: deep blue-violet, two panning ripple normals, the sky's colours in a fresnel sheen, glossy for the lanterns
    m = new_material("/Game/Materials/M_Water"); setup(m); g = G(m); wp = g.wpos(); t = cparam(g, "WaterTime")
    xy = g.div(g.mask(wp, r=True, g=True), g.mul(g.scalar("TileM", 3.0), 100.0))
    n1 = g.tex("NormalTex", T("T_Water_N"), ST.SAMPLERTYPE_NORMAL, g.add(xy, g.mul(g.c2(0.012, 0.05), t)))
    n2 = g.tex("NormalTex", T("T_Water_N"), ST.SAMPLERTYPE_NORMAL, g.add(g.mul(xy, 0.41), g.mul(g.c2(-0.01, 0.031), t)))
    nn = g.norm(g.add(g.mul(g.add(n1, n2), g.c3((1, 1, 0))), g.c3((0, 0, 2.2))))
    fr = fresnel(g, 4.0)
    col = g.lerp(g.vec("Deep", (0.004, 0.008, 0.022)), g.vec("Shallow", (0.012, 0.022, 0.05)), g.mul(fr, 0.5))
    g.out(col, "", MP.MP_BASE_COLOR); g.out(nn, "", MP.MP_NORMAL); g.out(g.scalar("Rough", 0.08), "", MP.MP_ROUGHNESS); g.out(g.scalar("Specular", 0.6), "", MP.MP_SPECULAR)
    sky = g.lerp(g.vec("SkyLow", (0.1, 0.12, 0.26)), g.vec("SkyHigh", (0.02, 0.03, 0.09)), g.sat(g.mul(g.one_minus(fr), 1.2)))
    g.out(g.mul(g.mul(sky, g.add(fr, 0.06)), g.scalar("Sheen", 0.75)), "", MP.MP_EMISSIVE_COLOR); g.done(); log("MAT M_Water")

    # M_Glass: lantern panes and the button jar: a faint warm tint, a glossy rim at grazing angles (translucent, lit by the forward pass)
    m = new_material("/Game/Materials/M_Glass"); setup(m, blend=BM.BLEND_TRANSLUCENT, shading=MSM.MSM_UNLIT, two_sided=True); g = G(m)
    fr = fresnel(g, 2.5); c = g.vec("Tint", (1, 0.92, 0.75))
    g.out(g.mul(g.add(g.mul(c, g.scalar("Glow", 0.15)), g.mul(g.c3((1, 0.95, 0.9)), g.mul(fr, 0.5))), g.scalar("Gain", 1.0)), "", MP.MP_EMISSIVE_COLOR)
    g.out(g.sat(g.add(g.scalar("Opacity", 0.12), g.mul(fr, 0.35))), "", MP.MP_OPACITY); g.done(); log("MAT M_Glass")

    # M_Cloud: felt cloud puffs lit pink-gold from below and the beacon side, violet in shade, thinning at the silhouette
    m = new_material("/Game/Materials/M_Cloud"); setup(m, blend=BM.BLEND_TRANSLUCENT, shading=MSM.MSM_UNLIT); g = G(m)
    nw = g.e(unreal.MaterialExpressionVertexNormalWS); nz = g.mask(nw, b=True); sun = g.norm(g.vec("SunDir", (0.9, -0.2, -0.15)))
    lit = g.sat(g.add(g.mul(g.dot(nw, sun), 0.6), 0.4))
    col = g.lerp(g.vec("Shade", (0.56, 0.47, 0.74)), g.vec("Lit", (1.0, 0.74, 0.64)), g.sat(g.add(g.mul(g.sub(0.0, nz), 0.35), g.mul(lit, 0.8))))
    g.out(g.mul(col, g.scalar("Gain", 1.12)), "", MP.MP_EMISSIVE_COLOR); g.out(g.mul(g.sat(g.mul(g.pw(g.ndotv(), 0.35), 2.2)), g.scalar("Opacity", 0.97)), "", MP.MP_OPACITY)
    g.done(); log("MAT M_Cloud")

    # M_Sky: the dusk dome (is sky): pink-gold at the horizon behind the beacon, violet above, a deep blue zenith with stars; the stars fade
    # toward the glow
    m = new_material("/Game/Materials/M_Sky"); setup(m, shading=MSM.MSM_UNLIT, two_sided=True); g = G(m)
    # a plain unlit sphere, not an "is sky" material: as a sky material the dome left parts of the frame uncovered (black, with the
    # engine's warning text drawn over the picture); set every build, because a rebuilt material keeps old properties
    try: m.set_editor_property("is_sky", False)
    except Exception as e: log("MAT_PROP_SKIP", "is_sky", str(e)[:60])
    dirv = g.norm(g.mul(g.e(unreal.MaterialExpressionCameraVectorWS), -1.0)); h = g.mask(dirv, b=True)
    sun = g.norm(g.vec("SunDir", (0.97, -0.21, 0.02))); sd = g.sat(g.dot(dirv, sun))
    horiz = g.lerp(g.vec("HorizonCool", (0.55, 0.36, 0.62)), g.vec("Horizon", (1.0, 0.56, 0.5)), g.pw(sd, 2.0))
    low = g.lerp(horiz, g.vec("Mid", (0.32, 0.26, 0.58)), g.sat(g.pw(g.sat(g.mul(h, 4.0)), 0.8)))
    sky = g.lerp(low, g.vec("Zenith", (0.06, 0.07, 0.22)), g.sat(g.mul(g.sub(h, 0.2), 1.25)))
    glow = g.mul(g.vec("SunGlow", (1.0, 0.62, 0.42)), g.mul(g.pw(sd, 9.0), 0.7))
    az = g.e(unreal.MaterialExpressionArctangent2Fast); g.c(g.mask(dirv, g=True), "", az, "Y"); g.c(g.mask(dirv, r=True), "", az, "X")
    suv = g.app(g.mul(az, 1.3), g.mul(h, 4.0))
    st = g.tex("StarTex", T("T_Stars"), ST.SAMPLERTYPE_COLOR, suv)
    stars = g.mul(g.mul(g.mask(st, r=True), g.sat(g.mul(g.sub(h, 0.12), 3.0))), g.mul(g.one_minus(g.pw(sd, 3.0)), g.scalar("Stars", 1.6)))
    # a gold sliver right on the horizon by the sun, then painted cloud wisps in a band above the horizon: lit pink-gold toward the
    # sun, lavender elsewhere, drifting very slowly (T_SkyWisps: azimuth across, elevation down)
    sliver = g.mul(g.vec("Sliver", (1.0, 0.72, 0.42)), g.mul(g.pw(sd, 4.0), g.sat(g.one_minus(g.mul(h, 7.0)))))
    wuv = g.app(g.add(g.mul(az, 0.3183), g.mul(g.e(unreal.MaterialExpressionTime), 0.0006)), g.mul(h, 2.4))
    wt = g.mask(g.tex("WispTex", T("T_SkyWisps"), ST.SAMPLERTYPE_COLOR, wuv), r=True)
    band = g.mul(g.sat(g.mul(g.sub(h, 0.01), 14.0)), g.sat(g.mul(g.sub(0.36, h), 3.0)))
    wcol = g.lerp(g.vec("WispShade", (0.5, 0.42, 0.68)), g.vec("WispLit", (1.0, 0.66, 0.62)), g.pw(sd, 1.6))
    sky = g.lerp(g.add(sky, sliver), wcol, g.mul(g.mul(wt, band), g.scalar("Wisps", 0.95)))
    below = g.sat(g.mul(g.sub(0.0, h), 8.0)); sky = g.lerp(g.add(sky, glow), g.vec("Below", (0.25, 0.2, 0.36)), below)
    g.out(g.mul(g.add(sky, g.mul(g.c3((1.0, 0.95, 0.85)), stars)), g.scalar("Gain", 1.0)), "", MP.MP_EMISSIVE_COLOR); g.done(); log("MAT M_Sky")

    # the C++ effects: rings (vertex colour), glyph cards (an atlas), soft dots (dust, steam, crumbs)
    m = new_material("/Game/Materials/M_Ring"); setup(m, blend=BM.BLEND_TRANSLUCENT, shading=MSM.MSM_UNLIT, two_sided=True); g = G(m)
    v = g.mask(g.uv(), g=True); across = g.pw(g.sat(g.mul(g.mul(v, g.one_minus(v)), 4.0)), 1.6); vc = g.vcol()
    g.out(g.mul(g.mask(vc, r=True, g=True, b=True), 1.6), "", MP.MP_EMISSIVE_COLOR); g.out(g.mul(across, g.mask(vc, al=True)), "", MP.MP_OPACITY); g.done(); log("MAT M_Ring")
    m = new_material("/Game/Materials/M_Fx"); setup(m, blend=BM.BLEND_TRANSLUCENT, shading=MSM.MSM_UNLIT, two_sided=True); g = G(m)
    c = g.sub(g.mul(g.uv(), 2.0), 1.0); soft = g.pw(g.sat(g.one_minus(g.dot(c, c))), 1.6); vc = g.vcol()
    g.out(g.mask(vc, r=True, g=True, b=True), "", MP.MP_EMISSIVE_COLOR); g.out(g.mul(soft, g.mask(vc, al=True)), "", MP.MP_OPACITY); g.done(); log("MAT M_Fx")
    # M_Steam: lit-looking soft puffs (unlit, shaded by their height in the puff) for the buns and the teapot
    m = new_material("/Game/Materials/M_Steam"); setup(m, blend=BM.BLEND_TRANSLUCENT, shading=MSM.MSM_UNLIT, two_sided=True); g = G(m)
    c = g.sub(g.mul(g.uv(), 2.0), 1.0); r2 = g.dot(c, c); soft = g.pw(g.sat(g.one_minus(r2)), 2.2)
    nz = g.tex("NoiseTex", T("T_Noise"), ST.SAMPLERTYPE_MASKS, g.add(g.mul(g.uv(), 0.6), g.mul(g.time(), g.c2(0.02, -0.05))))
    vc = g.vcol(); a = g.mul(g.mul(soft, g.add(0.5, g.mul(g.mask(nz, r=True), 0.8))), g.mask(vc, al=True))
    g.out(g.mask(vc, r=True, g=True, b=True), "", MP.MP_EMISSIVE_COLOR); g.out(g.sat(a), "", MP.MP_OPACITY); g.done(); log("MAT M_Steam")
    toon_post()


def toon_post():
    """a gentle two-band toon step on the lighting (blended at Toon), no outlines (the board is a soft render)"""
    m = new_material("/Game/Materials/M_ToonPost"); g = G(m)
    try: m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    except Exception as e: log("PP_DOMAIN_FAIL", str(e)[:80])
    for bl in ("BL_SCENE_COLOR_AFTER_DOF", "BL_BEFORE_TONEMAPPING"):
        try: m.set_editor_property("blendable_location", getattr(unreal.BlendableLocation, bl)); log("PP_LOCATION", bl); break
        except Exception as e: log("PP_LOCATION_TRY", bl, str(e)[:60])
    SID = unreal.SceneTextureId
    def st(idx):
        return g.e(unreal.MaterialExpressionSceneTexture, scene_texture_id=idx)
    sc = st(SID.PPI_POST_PROCESS_INPUT0); C = g.mask(sc, r=True, g=True, b=True, ao="Color")
    d = st(SID.PPI_DIFFUSE_COLOR); D = g.mask(d, r=True, g=True, b=True, ao="Color")
    lw = g.c3((0.2126, 0.7152, 0.0722)); lc = g.dot(C, lw); ld = g.mx(g.dot(D, lw), 0.025); L = g.div(lc, ld)
    x = g.mul(L, 2.0); fl = g.e(unreal.MaterialExpressionFloor); g.c(x, "", fl, "")
    fr = g.sub(x, fl); step = g.sat(g.mul(g.sub(fr, 0.35), 3.5)); step = g.mul(step, g.mul(step, g.sub(3.0, g.mul(step, 2.0))))
    q = g.div(g.add(fl, g.add(0.3, g.mul(step, 0.7))), 2.0); q = g.lerp(q, L, g.sat(g.mul(g.sub(L, 1.2), 1.4)))
    has = g.sat(g.mul(g.sub(g.dot(D, g.c3((1, 1, 1))), 0.02), 30.0))
    toned = g.mul(C, g.div(q, g.mx(L, 0.001)))
    g.out(g.lerp(C, toned, g.mul(g.scalar("Toon", 0.3), has)), "", MP.MP_EMISSIVE_COLOR); g.done(); log("MAT M_ToonPost")


# ------------------------------------------------------------------ instances from materials.json, plus the per-lot colour variants
KIND = {"glow": "M_Glow", "terrain": "M_Terrain", "water": "M_Water", "cloud": "M_Cloud", "foliage": "M_Foliage", "glass": "M_Glass", "fuzz": "M_Fuzz"}
OVERRIDES = {"BC_Shoji": {"EmissiveGain": 0.62}}
# vector overrides, tuned on stills in the game light: the banks dark and moonlit (they read as a lawn), lighter tray grooves (they read as black bars)
VOVERRIDES = {"BC_Terrain": {"GrassTint": "#55644F", "GrassTint2": "#4E5A66", "RockTint": "#8C867A"}, "BC_GrooveFloor": {"Tint": "#A07E60"}, "BC_GrooveWood": {"Tint": "#9A7458"}, "BC_Slab": {"Tint": "#C9A98E"}}
PALETTE = {}


def params_for(slot, d):
    k = d.get("kind", "char"); sc, vec, tex, sw = {}, {}, {}, {}
    if k == "glow":
        vec["EmissiveColor"] = lin(d.get("emissive", d.get("color", "#FFFFFF"))); sc["EmissiveGain"] = d.get("emissive_gain", 2.0)
        if d.get("tex") and T(d["tex"]): tex["BaseTex"] = T(d["tex"]); sc["TexAmt"] = d.get("tex_amt", 1.0)
        if d.get("battery"): sc["UseBattery"] = 1.0
        return sc, vec, tex, sw
    if k == "terrain":
        return {"TileGrass": 2.5, "TileRock": 2.0}, {"GrassTint": lin("#8E9A6A"), "GrassTint2": lin("#9AA272"), "RockTint": lin("#A8A496"), "SandTint": lin("#C8C0B0")}, tex, sw
    if k == "water": return {"TileM": 3.0}, {}, {}, sw
    if k == "glass": return {"Opacity": d.get("opacity", 0.15)}, {"Tint": lin(d.get("color", "#FFFFFF"))}, tex, sw
    if k == "cloud": return sc, vec, tex, sw
    if k == "fuzz":
        vec["Tint"] = lin(d.get("color", "#FFFFFF")); sc["Cut"] = d.get("cut", 0.55); sc["TileM"] = d.get("tile_m", 0.02); sw["Triplanar"] = True
        tex["BaseTex"] = T("T_Fuzz"); vec["RimColor"] = lin(d.get("sheen", "#FFF0E8")); sc["RimGain"] = d.get("rim", 0.16)
        return sc, vec, tex, sw
    vec["Tint"] = lin(d.get("color", "#FFFFFF")); sc["Rough"] = d.get("rough", 0.6); sc["Metallic"] = d.get("metal", 0.0)
    sc["Specular"] = d.get("spec", {"skin": 0.35, "eye": 1.0, "glass": 0.8, "far": 0.1}.get(k, 0.5)); sc["AO"] = 1.0
    if d.get("tex") and T(d["tex"]): tex["BaseTex"] = T(d["tex"])
    if d.get("normal") and T(d["normal"]): tex["NormalTex"] = T(d["normal"]); sc["NormalStrength"] = 1.0
    tm = d.get("tile_m", 0.0)
    if tm and tm > 0 and d.get("tex"): sw["Triplanar"] = True; sc["TileM"] = tm
    if d.get("cells"): sw["Atlas"] = True
    if d.get("tex") == "T_Stripes": sw["Stripes"] = True
    if k == "skin": vec["PatchColor"] = lin(d.get("blush", "#F08A86")); sc["PatchAmt"] = 0.85; sc["RimGain"] = 0.12; vec["RimColor"] = lin("#FFD2B8")
    if k in ("felt", "knit", "yarn", "wool", "plush"):
        # the felt look: a soft fibre sheen at grazing angles (fuzz), the fibre normal
        sc["RimGain"] = d.get("rim", 0.22 if k != "wool" else 0.3); vec["RimColor"] = lin(d.get("sheen", "#FFF4E6")); sc["Specular"] = d.get("spec", 0.3)
        if d.get("blush"): vec["PatchColor"] = lin(d["blush"]); sc["PatchAmt"] = 0.8; sc["PatchPow"] = 1.2
        if d.get("tan"): vec["TanColor"] = lin(d["tan"]); sc["TanAmt"] = 1.0
        if d.get("normal"): sc["NormalStrength"] = d.get("nstr", 0.8)
    if k == "lacquer": sc["Specular"] = d.get("spec", 0.6); sc["RimGain"] = 0.06; vec["RimColor"] = lin("#FFF6EE")
    if k == "paper": sc["Specular"] = 0.3; sc["RimGain"] = 0.08; vec["RimColor"] = lin("#FFF0D8")
    if k == "leather": sc["Specular"] = 0.45; sc["RimGain"] = 0.08; vec["RimColor"] = lin(d.get("sheen", "#F0D0B0"))
    if k == "stone": sc["Specular"] = 0.25; sc["RimGain"] = 0.04; vec["RimColor"] = lin("#FFF0D8")
    if k == "metal": sc["Specular"] = 0.6
    if k == "eye": sc["Specular"] = 1.0
    if k == "wood": sc["Specular"] = 0.3
    if k == "cloth": sc["RimGain"] = 0.12; vec["RimColor"] = lin("#FFE8D8")
    if not tm and d.get("tex") and k in ("felt", "knit", "yarn", "wool", "cloth", "wood", "plush", "paper", "lacquer"): sc["UVTile"] = d.get("uv_tile", 1.0)
    if k == "fur": vec["PatchColor"] = lin(d["patch"]); sc["PatchAmt"] = 1.0; vec["TanColor"] = lin(d["tan"]); sc["TanAmt"] = 1.0; sc["RimGain"] = 0.22; vec["RimColor"] = lin("#FFF4E6")
    if k == "bun": vec["PatchColor"] = lin(d["patch"]); sc["PatchAmt"] = 1.0; sc["PatchPow"] = 0.8
    if k == "hair": sc["RimGain"] = 0.18; vec["RimColor"] = lin(d.get("sheen", "#FFFFFF"))
    if k == "glass" and d.get("glow"): sc["EmissiveTexGain"] = d["glow"]
    if k == "far":   # a little self-light (distance), the baked AO in the folds, and the sun's warm haze up the slopes (vertex B)
        sc["EmissiveTexGain"] = 0.0; vec["EmissiveColor"] = lin(d.get("color")); sc["EmissiveGain"] = d.get("self", 0.14)
        if d.get("haze"): vec["PatchColor"] = lin(d["haze"]); sc["PatchAmt"] = d.get("haze_amt", 0.6); sc["PatchPow"] = 1.0
    if d.get("emissive"): vec["EmissiveColor"] = lin(d["emissive"]); sc["EmissiveGain"] = d.get("emissive_gain", 1.0)
    if d.get("two_sided") and k == "cloth": sc["SwayAmp"] = d.get("sway", 1.5)
    if k == "foliage": sc["SwayAmp"] = d.get("sway", 4.0); sc["RimGain"] = 0.1; vec["RimColor"] = lin("#FFF2D0")
    if k == "stone" and d.get("moss"): vec["PatchColor"] = lin(d["moss"]); sc["PatchAmt"] = 0.85; sc["PatchPow"] = 1.0
    return sc, vec, tex, sw


def instances():
    mats = {}
    for f in sorted(glob.glob(os.path.join(GEN, "*", "materials.json"))): mats.update(json.load(open(f)))
    n = 0
    for slot, d in mats.items():
        k = d.get("kind", "char"); parent_name = KIND.get(k, "M_CharTwoSided" if d.get("two_sided") else "M_Char")
        if k == "foliage" and d.get("masked"): parent_name = "M_FoliageMasked"
        parent = ensure(f"/Game/Materials/{parent_name}")
        if not parent: log("NO_PARENT", parent_name); continue
        sc, vec, tex, sw = params_for(slot, d); sc.update(OVERRIDES.get(slot, {})); vec.update({k2: lin(v2) for k2, v2 in VOVERRIDES.get(slot, {}).items()})
        a = mi(f"/Game/Materials/MI_{slot}", parent); mi_set(a, scalars=sc, vectors=vec, textures=tex, switches=sw); n += 1
        # colour variants the game picks per lot (MI_BC_Plaster_pink ...) and atlas cells (MI_BC_ShopSign_3 ...)
        group = slot.replace("BC_", "")
        if group in PALETTE:
            for cname, hexc in PALETTE[group].items():
                v2 = dict(vec); v2["Tint"] = lin(hexc); b = mi(f"/Game/Materials/MI_{slot}_{cname}", parent); mi_set(b, scalars=sc, vectors=v2, textures=tex, switches=sw); n += 1
        if d.get("cells"):
            for c in range(int(d["cells"])):
                s2 = dict(sc); s2["Cell"] = float(c); b = mi(f"/Game/Materials/MI_{slot}_{c}", parent); mi_set(b, scalars=s2, vectors=vec, textures=tex, switches=sw); n += 1
    log("instances", n)


# ------------------------------------------------------------------ meshes
def import_mesh(src, dest):
    pl = unreal.new_object(unreal.InterchangeGenericAssetsPipeline)
    pl.material_pipeline.set_editor_property("import_materials", False)
    try: pl.material_pipeline.texture_pipeline.set_editor_property("import_textures", False)
    except Exception: pass
    mp = pl.mesh_pipeline
    try: mp.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    except Exception: pass
    mp.set_editor_property("build_nanite", False); mp.set_editor_property("generate_lightmap_u_vs", False)
    try: pl.common_meshes_properties.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
    except Exception: pass
    params = unreal.ImportAssetParameters(); params.is_automated = True; params.replace_existing = True; params.override_pipelines.append(unreal.SoftObjectPath(pl.get_path_name()))
    unreal.InterchangeManager.get_interchange_manager_scripted().import_asset(dest, unreal.InterchangeManager.create_source_data(src), params)


def slot_material(slot):
    p = f"/Game/Materials/MI_{slot}"; return unreal.load_asset(p) if eal.does_asset_exist(p) else None


KITS = {"env": "/Game/Kits/Env", "props": "/Game/Kits/Props", "garden": "/Game/Kits/Garden", "meshy": "/Game/Kits/Kit3Meshy"}   # Kit3*: wins by name (BCAssets)


def kits():
    n = 0; tris = []
    for kit, dest in KITS.items():
        for f in sorted(glob.glob(os.path.join(GEN, kit, "glb", "*.glb"))):
            name = os.path.splitext(os.path.basename(f))[0]
            if name.startswith("SK_"): continue
            path = f"{dest}/{name}"
            if stamp_changed(path, f) or not eal.does_asset_exist(path):
                st, probs, notes = glbcheck.check(f)
                if st == "FAIL": log("GLB_UV_FAIL", name, probs[:3]); REPORT["uv_fail"].append(name)
                import_mesh(f, dest)
            me = ensure(path)
            if not me or not isinstance(me, unreal.StaticMesh): log("MESH_FAILED", name); continue
            for i, s in enumerate(me.static_materials):
                mm = slot_material(str(s.material_slot_name))
                if mm: me.set_material(i, mm)
                else: REPORT["missing_slots"].setdefault(str(s.material_slot_name), name)
            smes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
            try: smes.remove_collisions(me)
            except Exception: pass
            if name in ("SM_Banks", "SM_BridgeDeck", "SM_Hill"):
                # the ground the game traces placements onto collides as its own triangles
                try:
                    bs = me.get_editor_property("body_setup"); bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                except Exception as e: log("COLLISION_FLAG_FAIL", name, str(e)[:80])
            eal.save_loaded_asset(me, False); n += 1
            try: tris.append((me.get_num_triangles(0), name))
            except Exception: pass
    REPORT["meshes"] = n; log("meshes", n, "missing_slots", REPORT["missing_slots"]); log("heaviest", sorted(tris, reverse=True)[:8])


def import_skel(src, dest):
    if eal.does_directory_exist(dest):
        for x in eal.list_assets(dest, True, False): eal.delete_asset(x)
    pl = unreal.new_object(unreal.InterchangeGenericAssetsPipeline)
    def P(o, k, v):
        try: o.set_editor_property(k, v)
        except Exception as e: log("SKEL_SKIP", k, str(e)[:80])
    P(pl.material_pipeline, "import_materials", False); P(pl.material_pipeline.texture_pipeline, "import_textures", False)
    mp = pl.mesh_pipeline; P(mp, "import_skeletal_meshes", True); P(mp, "import_static_meshes", False); P(mp, "build_nanite", False); P(mp, "create_physics_asset", False); P(mp, "import_morph_targets", False)
    cp = pl.common_meshes_properties; P(cp, "force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH); P(cp, "recompute_normals", False); P(cp, "recompute_tangents", True)
    P(pl.animation_pipeline, "import_animations", False); P(pl, "use_source_name_for_asset", False)
    params = unreal.ImportAssetParameters(); params.is_automated = True; params.replace_existing = True; params.override_pipelines.append(unreal.SoftObjectPath(pl.get_path_name()))
    unreal.InterchangeManager.get_interchange_manager_scripted().import_asset(dest, unreal.InterchangeManager.create_source_data(src), params)
    for x in eal.list_assets(dest, True, False):
        ad = eal.find_asset_data(x); cls = str(ad.asset_class_path.asset_name)
        if cls != "SkeletalMesh": continue
        a = ad.get_asset(); b = a.get_bounds(); log("SKEL_MESH", ad.asset_name, "extent", b.box_extent, "origin", b.origin)
        slots = list(a.materials)
        for i, m in enumerate(slots):
            mm = slot_material(str(m.material_slot_name))
            if mm: m.set_editor_property("material_interface", mm); slots[i] = m
            else: REPORT["missing_slots"].setdefault(str(m.material_slot_name), str(ad.asset_name))
        a.set_editor_property("materials", slots); REPORT["skel"].append(str(ad.asset_name))
    eal.save_directory(dest, True, True); log("SKEL_IMPORTED", dest)


def chars():
    for src in sorted(glob.glob(os.path.join(GEN, "cast", "glb", "SK_*.glb")) + glob.glob(os.path.join(GEN, "far", "glb", "SK_*.glb"))):
        nm = os.path.splitext(os.path.basename(src))[0].replace("SK_", "", 1); dest = "/Game/Characters/" + nm
        if stamp_changed(dest, src) or not eal.does_directory_exist(dest): import_skel(src, dest)


def audio():
    tasks = []
    for f in sorted(glob.glob(os.path.join(GEN, "audio", "*", "*.wav"))):
        cat = os.path.basename(os.path.dirname(f)); name = os.path.splitext(os.path.basename(f))[0]
        if not stamp_changed(f"/Game/Audio/{cat}/{name}", f) and eal.does_asset_exist(f"/Game/Audio/{cat}/{name}"): continue
        t = unreal.AssetImportTask(); t.filename = f; t.destination_path = f"/Game/Audio/{cat}"; t.destination_name = name; t.automated = True; t.replace_existing = True; t.save = True; tasks.append(t)
    if tasks: at.import_asset_tasks(tasks)
    log("audio imported", len(tasks))


def ui():
    n = 0
    for f in sorted(glob.glob(os.path.join(GEN, "ui", "tex", "*.png"))): import_tex(f, "/Game/UI", os.path.basename(f)[:-4], "ui"); n += 1
    log("ui textures", n)


def level():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if eal.does_asset_exist(MAP):
        les.load_level(MAP); olds = list(eas.get_all_level_actors()); eas.destroy_actors(olds); log("LEVEL_CLEARED", len(olds))
    else: log("LEVEL_NEW", les.new_level(MAP, False))
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); ws = world.get_world_settings()
    ws.set_editor_property("force_no_precomputed_lighting", True)
    gm = unreal.load_class(None, "/Script/MyGame.BCGameMode")
    if gm: ws.set_editor_property("default_game_mode", gm)
    else: log("LEVEL_WARN no BCGameMode class (build the C++ first)")
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 300)); ps.set_actor_label("PlayerStart")
    try: log("LEVEL_BRUSH_ENGINE_MATERIALS_CLEARED", unreal.BCDevTools.clear_brush_engine_materials(world))
    except Exception as e: log("LEVEL_BRUSH_CLEAR_FAILED", str(e)[:120])
    les.save_current_level(); unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True); log("LEVEL_SAVED")


try:
    if "textures" in ONLY or "materials" in ONLY: textures()
    if "materials" in ONLY: materials(); instances()
    if "kits" in ONLY: kits()
    if "chars" in ONLY: chars()
    if "audio" in ONLY: audio()
    if "ui" in ONLY: ui()
    if "level" in ONLY: level()
    log("REPORT", json.dumps(REPORT)[:1500])
except Exception:
    log("ERROR", traceback.format_exc())

"""Unreal editor Python (5.8): import an environment's textures and meshes, build the master materials and every material
instance, and assign them. Run headless:
  UnrealEditor-Cmd <Project>.uproject -run=pythonscript -script=Tools/ue_import.py -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -unattended
Reads RawAssets/ (Material Maker maps, Poly Haven textures, generated FBX + JSON manifests, kit, terrain, Instant Meshes hero).
Logs FC_IMPORT lines; FC_PROBLEM for anything missing."""
import unreal, os, json, glob

G = os.environ.get("PROJECT_DIR", os.getcwd())   # the Unreal project folder
RAW = G + "/RawAssets"
PLAN = json.load(open(G + "/Docs/plan.json"))
at = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
problems = []

def log(*a): unreal.log("FC_IMPORT " + " ".join(str(x) for x in a))
def problem(*a):
    problems.append(" ".join(str(x) for x in a)); unreal.log_warning("FC_PROBLEM " + " ".join(str(x) for x in a))

# ------------------------------------------------------------------------------------------------ textures
TEX_CACHE = {}
def import_tex(path, dest, kind, force=False):
    """kind: color | normal_gl | normal_dx | mask | hdr"""
    if not path or not os.path.exists(path):
        problem("texture file missing", path); return None
    key = (path, kind)
    if key in TEX_CACHE: return TEX_CACHE[key]
    name = "T_" + os.path.splitext(os.path.basename(path))[0].replace(".", "_").replace(" ", "_").replace("-", "_")
    if kind == "hdr": name = "HDR_" + os.path.basename(os.path.dirname(path))
    if force:   # regenerated source (e.g. a re-bake): name the asset by content so old pixels are never reused
        import hashlib
        name += "_" + hashlib.sha256(open(path, "rb").read()).hexdigest()[:8]
    full = dest + "/" + name
    if not eal.does_asset_exist(full):
        t = unreal.AssetImportTask(); t.filename = path; t.destination_path = dest; t.destination_name = name
        t.automated = True; t.replace_existing = True; t.save = False
        at.import_asset_tasks([t])
    tex = unreal.load_asset(full)
    if tex is None:
        problem("texture import failed", path); return None
    if kind in ("normal_gl", "normal_dx"):
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", kind == "normal_gl")
    elif kind == "mask":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    elif kind == "color":
        tex.set_editor_property("srgb", True)
    eal.save_loaded_asset(tex)
    TEX_CACHE[key] = tex
    return tex

MM = {}
for n in ("fc_fresh_snow", "fc_wind_snow", "fc_snow_block", "fc_river_ice", "fc_frost_wood"):
    d = RAW + "/materialmaker/" + n
    MM[n] = {"albedo": import_tex(d + "/%s_albedo.png" % n, "/Game/FC/Textures/MM", "color"),
             "normal": import_tex(d + "/%s_normal.png" % n, "/Game/FC/Textures/MM", "normal_dx"),
             "orm": import_tex(d + "/%s_orm.png" % n, "/Game/FC/Textures/MM", "mask")}
PHT = {}
for n in ("snow_02", "snow_01", "pine_bark", "wood_planks_grey", "rock_face_03"):
    d = RAW + "/polyhaven/" + n
    PHT[n] = {"albedo": import_tex(glob.glob(d + "/*_diff_2k.*")[0], "/Game/FC/Textures/PH", "color"),
              "normal": import_tex(glob.glob(d + "/*_nor_gl_2k.*")[0], "/Game/FC/Textures/PH", "normal_gl"),
              "orm": import_tex(glob.glob(d + "/*_arm_2k.*")[0], "/Game/FC/Textures/PH", "mask")}
HDR = import_tex(glob.glob(RAW + "/polyhaven/kloppenheim_06_puresky/*.hdr")[0], "/Game/FC/Textures", "hdr")
HERO_TEX = import_tex(RAW + "/generated/instantmeshes/out/low_baked.png", "/Game/FC/Textures/IM", "color", force=True)
log("textures", len(TEX_CACHE))

# ------------------------------------------------------------------------------------------------ master materials
def new_material(name):
    path = "/Game/FC/Materials/" + name
    if eal.does_asset_exist(path): eal.delete_asset(path)
    return at.create_asset(name, "/Game/FC/Materials", unreal.Material, unreal.MaterialFactoryNew())
def E(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e
def C(a, ao, b, bi): mel.connect_material_expressions(a, ao, b, bi)
def P(a, ao, prop): mel.connect_material_property(a, ao, prop)
def scalar(m, name, val, x, y): return E(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=val)
def vec(m, name, val, x, y): return E(m, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name, default_value=val)
def tex2d(m, name, tex, sampler, x, y, uv=None):
    e = E(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y, parameter_name=name, texture=tex, sampler_type=sampler)
    if uv is not None: C(uv[0], uv[1], e, "UVs")
    return e
def op(m, cls, a, b, x, y, ao="", bo=""):
    e = E(m, cls, x, y); C(a, ao, e, "A"); C(b, bo, e, "B"); return e
def lerp(m, a, b, alpha, x, y, ao="", bo="", alo=""):
    e = E(m, unreal.MaterialExpressionLinearInterpolate, x, y); C(a, ao, e, "A"); C(b, bo, e, "B"); C(alpha, alo, e, "Alpha"); return e
def mask(m, src, r, g, b, a, x, y, so=""):
    e = E(m, unreal.MaterialExpressionComponentMask, x, y, r=r, g=g, b=b, a=a); C(src, so, e, ""); return e
def const(m, v, x, y): return E(m, unreal.MaterialExpressionConstant, x, y, r=v)
def const3(m, v, x, y): return E(m, unreal.MaterialExpressionConstant3Vector, x, y, constant=unreal.LinearColor(v[0], v[1], v[2], 1))
def sat(m, a, x, y, ao=""):
    e = E(m, unreal.MaterialExpressionSaturate, x, y); C(a, ao, e, ""); return e
def usage(m, spline=False):
    for p in ("used_with_instanced_static_meshes", "used_with_nanite", "used_with_static_lighting"):
        try: m.set_editor_property(p, True)
        except Exception as ex: log("usage flag", p, ex)
    if spline: m.set_editor_property("used_with_spline_meshes", True)

def snow_layer(m, x0, y0, base_col, base_n, base_r, base_ao, base_metal, n_strength=None):
    """Adds a world-projected snow layer driven by the up-facing vertex normal. Returns (col, normal, rough, ao, metal)."""
    wp = E(m, unreal.MaterialExpressionWorldPosition, x0, y0)
    xy = mask(m, wp, True, True, False, False, x0 + 150, y0)
    sc = scalar(m, "SnowScale", 160.0, x0 + 150, y0 + 80)
    uv = op(m, unreal.MaterialExpressionDivide, xy, sc, x0 + 300, y0)
    sa = tex2d(m, "SnowAlbedo", MM["fc_fresh_snow"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, x0 + 450, y0, (uv, ""))
    sn = tex2d(m, "SnowNormal", MM["fc_fresh_snow"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, x0 + 450, y0 + 220, (uv, ""))
    vn = E(m, unreal.MaterialExpressionVertexNormalWS, x0, y0 + 420)
    nz = mask(m, vn, False, False, True, False, x0 + 150, y0 + 420)
    jit = op(m, unreal.MaterialExpressionMultiply, sa, scalar(m, "SnowBreakup", 0.6, x0 + 300, y0 + 560), x0 + 450, y0 + 500, "R")
    nz2 = op(m, unreal.MaterialExpressionAdd, nz, jit, x0 + 600, y0 + 420)
    st = op(m, unreal.MaterialExpressionSubtract, nz2, scalar(m, "SnowStart", 0.95, x0 + 600, y0 + 560), x0 + 750, y0 + 420)
    sh = op(m, unreal.MaterialExpressionMultiply, st, scalar(m, "SnowSharp", 4.0, x0 + 750, y0 + 560), x0 + 900, y0 + 420)
    s1 = sat(m, sh, x0 + 1050, y0 + 420)
    amt = op(m, unreal.MaterialExpressionMultiply, s1, scalar(m, "SnowAmount", 0.55, x0 + 1050, y0 + 560), x0 + 1200, y0 + 420)
    col = lerp(m, base_col[0], sa, amt, x0 + 1400, y0, base_col[1], "RGB")
    nrm = lerp(m, base_n[0], sn, amt, x0 + 1400, y0 + 200, base_n[1], "RGB")
    rgh = lerp(m, base_r[0], const(m, 0.8, x0 + 1250, y0 + 650), amt, x0 + 1400, y0 + 400, base_r[1])
    met = lerp(m, base_metal[0], const(m, 0.0, x0 + 1250, y0 + 720), amt, x0 + 1400, y0 + 550, base_metal[1])
    return col, nrm, rgh, base_ao, met

def build_surface(name, foliage=False):
    m = new_material(name)
    if foliage:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property("opacity_mask_clip_value", 0.4)
    usage(m, spline=not foliage)
    tc = E(m, unreal.MaterialExpressionTextureCoordinate, -1600, 0)
    til = vec(m, "Tiling", unreal.LinearColor(1, 1, 0, 0), -1600, 120)
    tilm = mask(m, til, True, True, False, False, -1450, 120)
    uv = op(m, unreal.MaterialExpressionMultiply, tc, tilm, -1300, 0)
    bc = tex2d(m, "BaseColor", MM["fc_frost_wood"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1100, -300, (uv, ""))
    nt = tex2d(m, "Normal", MM["fc_frost_wood"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1100, 0, (uv, ""))
    orm = tex2d(m, "ORM", MM["fc_frost_wood"]["orm"], unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -1100, 300, (uv, ""))
    tint = vec(m, "Tint", unreal.LinearColor(1, 1, 1, 1), -900, -420)
    bct = op(m, unreal.MaterialExpressionMultiply, bc, tint, -750, -300, "RGB")
    flat = const3(m, (0, 0, 1), -900, 120)
    ns = scalar(m, "NormalStrength", 1.0, -900, 200)
    nrm0 = lerp(m, flat, nt, ns, -750, 0, "", "RGB")
    col, nrm, rgh, ao, met = snow_layer(m, -700, 600, (bct, ""), (nrm0, ""), (orm, "G"), (orm, "R"), (orm, "B"))
    P(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    P(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    if foliage:   # glossy leaves go mirror-like at grazing angles
        rgh = op(m, unreal.MaterialExpressionMax, rgh, scalar(m, "FoliageRoughMin", 0.55, 500, 700), 650, 650)
    P(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)
    P(met, "", unreal.MaterialProperty.MP_METALLIC)
    P(ao[0], ao[1], unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    em = vec(m, "Emissive", unreal.LinearColor(0, 0, 0, 0), 900, 900)
    P(em, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if foliage:
        P(bc, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        sss = op(m, unreal.MaterialExpressionMultiply, bct, vec(m, "Subsurface", unreal.LinearColor(0.55, 0.62, 0.35, 1), 700, 1100), 900, 1100, "", "RGB")
        P(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.recompile_material(m); eal.save_loaded_asset(m)
    log("material", name)
    return m

def build_terrain():
    m = new_material("M_FC_Terrain"); usage(m)
    wp = E(m, unreal.MaterialExpressionWorldPosition, -2000, 0)
    xy = mask(m, wp, True, True, False, False, -1850, 0)
    def proj(scale_name, val, x, y):
        return op(m, unreal.MaterialExpressionDivide, xy, scalar(m, scale_name, val, x, y + 80), x + 150, y)
    uv_s = proj("SnowPhotoScale", 380.0, -1700, -400)
    uv_d = proj("DetailScale", 110.0, -1700, 0)
    uv_m = proj("MacroScale", 2600.0, -1700, 400)
    sa = tex2d(m, "SnowPhoto", PHT["snow_02"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1400, -500, (uv_s, ""))
    sn = tex2d(m, "SnowPhotoN", PHT["snow_02"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1400, -250, (uv_s, ""))
    so = tex2d(m, "SnowPhotoORM", PHT["snow_02"]["orm"], unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -1400, 0, (uv_s, ""))
    dn = tex2d(m, "DetailN", MM["fc_fresh_snow"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1400, 250, (uv_d, ""))
    ma = tex2d(m, "Macro", MM["fc_wind_snow"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1400, 500, (uv_m, ""))
    # rock on steep faces: side projection (x + y, z)
    yz = E(m, unreal.MaterialExpressionAppendVector, -1700, 800)
    sumxy = op(m, unreal.MaterialExpressionAdd, mask(m, wp, True, False, False, False, -1850, 760), mask(m, wp, False, True, False, False, -1850, 840), -1750, 800)
    C(sumxy, "", yz, "A"); C(mask(m, wp, False, False, True, False, -1850, 920), "", yz, "B")
    uv_r = op(m, unreal.MaterialExpressionDivide, yz, scalar(m, "RockScale", 170.0, -1700, 920), -1550, 800)
    ra = tex2d(m, "Rock", PHT["rock_face_03"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1400, 750, (uv_r, ""))
    rn = tex2d(m, "RockN", PHT["rock_face_03"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -1400, 1000, (uv_r, ""))
    ro = tex2d(m, "RockORM", PHT["rock_face_03"]["orm"], unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -1400, 1250, (uv_r, ""))
    # snow colour: photo snow x macro wind snow, cooled slightly
    mac = lerp(m, const(m, 1.0, -1100, 600), ma, scalar(m, "MacroAmount", 0.08, -1100, 680), -950, 500, "", "R")
    scol = op(m, unreal.MaterialExpressionMultiply, sa, mac, -800, -500, "RGB")
    scol2 = op(m, unreal.MaterialExpressionMultiply, scol, vec(m, "SnowTint", unreal.LinearColor(1.12, 1.16, 1.22, 1), -950, -650), -650, -500, "", "RGB")
    sn2 = lerp(m, sn, dn, scalar(m, "DetailMix", 0.3, -950, 300), -800, -200, "RGB", "RGB")
    vn = E(m, unreal.MaterialExpressionVertexNormalWS, -1100, 1500)
    nz = mask(m, vn, False, False, True, False, -950, 1500)
    st = op(m, unreal.MaterialExpressionSubtract, nz, scalar(m, "RockStart", 0.80, -950, 1600), -800, 1500)
    snowm = sat(m, op(m, unreal.MaterialExpressionMultiply, st, scalar(m, "RockSharp", 6.0, -800, 1600), -650, 1500), -500, 1500)
    rdark = op(m, unreal.MaterialExpressionMultiply, ra, vec(m, "RockTint", unreal.LinearColor(0.42, 0.42, 0.45, 1), -500, 700), -400, 700, "RGB", "RGB")
    col = lerp(m, rdark, scol2, snowm, -300, -300)
    nrm = lerp(m, rn, sn2, snowm, -300, 0, "RGB")
    # snow is rough: the photo's roughness goes mirror-like at grazing angles, so clamp it
    srough = op(m, unreal.MaterialExpressionMax, so, scalar(m, "SnowRoughMin", 0.78, -600, 420), -450, 360, "G")
    rgh = lerp(m, ro, srough, snowm, -300, 300, "G")
    P(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    P(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    P(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)
    P(scalar(m, "Specular", 0.35, -300, 500), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(m); eal.save_loaded_asset(m); log("material M_FC_Terrain")
    return m

def build_ice():
    m = new_material("M_FC_Ice"); usage(m)
    wp = E(m, unreal.MaterialExpressionWorldPosition, -1400, 0)
    uv = op(m, unreal.MaterialExpressionDivide, mask(m, wp, True, True, False, False, -1250, 0), scalar(m, "IceScale", 300.0, -1250, 100), -1100, 0)
    ia = tex2d(m, "IceAlbedo", MM["fc_river_ice"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -900, -200, (uv, ""))
    inn = tex2d(m, "IceN", MM["fc_river_ice"]["normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -900, 100, (uv, ""))
    uv2 = op(m, unreal.MaterialExpressionDivide, mask(m, wp, True, True, False, False, -1250, 400), scalar(m, "FrostScale", 140.0, -1250, 500), -1100, 400)
    fr = tex2d(m, "Frost", MM["fc_fresh_snow"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -900, 400, (uv2, ""))
    fm = sat(m, op(m, unreal.MaterialExpressionMultiply, op(m, unreal.MaterialExpressionSubtract, fr, const(m, 0.86, -750, 600), -600, 450, "R"), const(m, 6.0, -600, 600), -450, 450), -300, 450)
    col = lerp(m, op(m, unreal.MaterialExpressionMultiply, ia, const(m, 0.8, -750, -100), -600, -200, "RGB"), fr, fm, -200, -200, "", "RGB")
    rg = lerp(m, const(m, 0.05, -400, 200), const(m, 0.55, -400, 260), fm, -200, 200)
    P(col, "", unreal.MaterialProperty.MP_BASE_COLOR); P(inn, "RGB", unreal.MaterialProperty.MP_NORMAL)
    P(rg, "", unreal.MaterialProperty.MP_ROUGHNESS); P(const(m, 0.6, -200, 400), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(m); eal.save_loaded_asset(m); log("material M_FC_Ice")
    return m

def build_sky():
    m = new_material("M_FC_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    try: m.set_editor_property("is_sky", True)
    except Exception as ex: log("is_sky", ex)
    usage(m)
    cv = E(m, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    neg = op(m, unreal.MaterialExpressionMultiply, cv, const(m, -1.0, -900, 120), -750, 0)
    cube = E(m, unreal.MaterialExpressionTextureSampleParameterCube, -550, 0, parameter_name="Sky", texture=HDR)
    C(neg, "", cube, "UVs")
    out = op(m, unreal.MaterialExpressionMultiply, cube, scalar(m, "SkyIntensity", 1.0, -550, 250), -300, 0, "RGB")
    P(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m); eal.save_loaded_asset(m); log("material M_FC_Sky")
    return m

def build_coals():
    m = new_material("M_FC_Coals"); usage(m)
    tc = E(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    t = tex2d(m, "Pattern", MM["fc_fresh_snow"]["albedo"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -700, 0, (tc, ""))
    hot = sat(m, op(m, unreal.MaterialExpressionMultiply, op(m, unreal.MaterialExpressionSubtract, t, const(m, 0.84, -550, 150), -400, 0, "R"), const(m, 8.0, -400, 150), -250, 0), -100, 0)
    em = op(m, unreal.MaterialExpressionMultiply, hot, vec(m, "Glow", unreal.LinearColor(7.0, 1.7, 0.35, 1), -250, 250), 50, 0, "", "RGB")
    P(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    P(const3(m, (0.04, 0.035, 0.03), 50, 200), "", unreal.MaterialProperty.MP_BASE_COLOR)
    P(const(m, 0.8, 50, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m); eal.save_loaded_asset(m); log("material M_FC_Coals")
    return m

def build_flake():
    m = new_material("M_FC_Flake"); usage(m)
    P(const3(m, (0.9, 0.93, 0.96), 0, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    P(const3(m, (0.9, 0.95, 1.05), 0, 120), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    P(const(m, 0.7, 0, 240), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m); eal.save_loaded_asset(m); log("material M_FC_Flake")
    return m

M_SURF = build_surface("M_FC_Surface")
M_FOL = build_surface("M_FC_Foliage", foliage=True)
M_TER = build_terrain(); M_ICE = build_ice(); M_SKY = build_sky(); M_COAL = build_coals(); M_FLAKE = build_flake()

def mi(name, parent, textures=None, scalars=None, vectors=None, folder="/Game/FC/Materials/Instances"):
    path = folder + "/" + name
    if eal.does_asset_exist(path): eal.delete_asset(path)
    inst = at.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(inst, parent)
    for k, v in (textures or {}).items():
        if v is not None: mel.set_material_instance_texture_parameter_value(inst, k, v)
    for k, v in (scalars or {}).items(): mel.set_material_instance_scalar_parameter_value(inst, k, v)
    for k, v in (vectors or {}).items(): mel.set_material_instance_vector_parameter_value(inst, k, v)
    mel.update_material_instance(inst); eal.save_loaded_asset(inst)
    return inst

def tex_set(d): return {"BaseColor": d["albedo"], "Normal": d["normal"], "ORM": d["orm"]}
KIT_MI = {
    "M_SnowBlock": mi("MI_SnowBlock", M_SURF, tex_set(MM["fc_snow_block"]), {"SnowAmount": 0.35, "SnowStart": 0.8, "NormalStrength": 1.0}),
    "M_Plank": mi("MI_Plank", M_SURF, tex_set(MM["fc_frost_wood"]), {"SnowAmount": 0.75, "SnowStart": 0.75}),
    "M_Rope": mi("MI_Rope", M_SURF, tex_set(MM["fc_frost_wood"]), {"SnowAmount": 0.25, "SnowStart": 0.9, "NormalStrength": 0.6},
                 {"Tint": unreal.LinearColor(1.25, 1.0, 0.72, 1), "Tiling": unreal.LinearColor(0.35, 3.0, 0, 0)}),
    "M_Post": mi("MI_Post", M_SURF, tex_set(PHT["pine_bark"]), {"SnowAmount": 0.85, "SnowStart": 0.85}),
    "M_Liana": mi("MI_Liana", M_SURF, tex_set(PHT["pine_bark"]), {"SnowAmount": 0.6, "SnowStart": 0.7, "NormalStrength": 0.8},
                  {"Tint": unreal.LinearColor(0.55, 0.62, 0.42, 1), "Tiling": unreal.LinearColor(0.5, 4.0, 0, 0)}),
    "M_Coals": mi("MI_Coals", M_COAL),
    "M_Flake": mi("MI_Flake", M_FLAKE),
    "M_Sky": mi("MI_Sky", M_SKY, {"Sky": HDR}, {"SkyIntensity": 1.0}),
    "M_Terrain": mi("MI_Terrain", M_TER),
    "M_Ice": mi("MI_Ice", M_ICE),
    "M_RootHero": mi("MI_RootHero", M_SURF, {"BaseColor": HERO_TEX}, {"SnowAmount": 0.7, "SnowStart": 0.8, "NormalStrength": 0.0}),
}

# ------------------------------------------------------------------------------------------------ meshes
def import_fbx(path, name, nanite=False, collision=False, dest="/Game/FC/Meshes"):
    full = dest + "/" + name
    if eal.does_asset_exist(full): eal.delete_asset(full)
    t = unreal.AssetImportTask(); t.filename = path; t.destination_path = dest; t.destination_name = name
    t.automated = True; t.replace_existing = True; t.save = False
    o = unreal.FbxImportUI()
    o.set_editor_property("import_mesh", True); o.set_editor_property("import_materials", False)
    o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
    o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    sm = o.get_editor_property("static_mesh_import_data")
    sm.set_editor_property("combine_meshes", True)
    sm.set_editor_property("import_uniform_scale", 100.0)   # Blender FBX is written in metres; UE reads cm
    sm.set_editor_property("generate_lightmap_u_vs", False)
    sm.set_editor_property("auto_generate_collision", collision)   # terrain needs a body setup for complex traces
    try: sm.set_editor_property("build_nanite", nanite)
    except Exception as ex: log("build_nanite option", ex)
    sm.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t.options = o
    at.import_asset_tasks([t])
    mesh = unreal.load_asset(full)
    if mesh is None:
        problem("mesh import failed", path); return None
    if nanite:
        try:
            ns = mesh.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", True)
            mesh.set_editor_property("nanite_settings", ns)
        except Exception as ex: log("nanite settings", name, ex)
    if collision:
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            log("collision complex-as-simple", name)
        else:
            problem("no body setup on", name)
    return mesh

def assign(mesh, slot_to_mi):
    mats = mesh.get_editor_property("static_materials")
    for i, sm in enumerate(mats):
        slot = str(sm.get_editor_property("material_slot_name"))
        inst = slot_to_mi(slot, i)
        if inst is None: problem("no material for slot", mesh.get_name(), slot); continue
        mesh.set_material(i, inst)
    eal.save_loaded_asset(mesh)

# kit + terrain + ice + hero root
for f in sorted(glob.glob(RAW + "/generated/kit/*.fbx")):
    n = os.path.splitext(os.path.basename(f))[0]
    mesh = import_fbx(f, n)
    if mesh: assign(mesh, lambda slot, i: KIT_MI.get(slot.split(".")[0]))
for n, nanite, col in (("SM_Terrain", False, True), ("SM_Ice", False, False)):
    mesh = import_fbx(RAW + "/generated/terrain/%s.fbx" % n, n, nanite, col)
    if mesh: assign(mesh, lambda slot, i, n=n: KIT_MI["M_Terrain" if n == "SM_Terrain" else "M_Ice"])
hero = import_fbx(RAW + "/generated/instantmeshes/root_cluster_hero.fbx", "SM_root_cluster_hero")
if hero: assign(hero, lambda slot, i: KIT_MI["M_RootHero"])

# Poly Haven variants: one MI per slot from the manifest
snow_by_id = {s[0]: s[4] for s in PLAN["scatter"]}
nanite_tris = 60000
count = 0
for js in sorted(glob.glob(RAW + "/generated/fbx/*.json")):
    man = json.load(open(js)); vid = man["id"]; aid = man.get("asset", vid)
    name = "SM_" + vid.replace("__", "_")
    mesh = import_fbx(js[:-5] + ".fbx", name, nanite=man["tris"] > nanite_tris)
    if mesh is None: continue
    insts = {}
    for k, s in enumerate(man["slots"]):
        dest = "/Game/FC/Textures/PH/" + aid
        tex = {"BaseColor": import_tex(s["base"], dest, "color") if s["base"] else None,
               "Normal": import_tex(s["normal"], dest, "normal_gl") if s["normal"] else None,
               "ORM": import_tex(s["arm"], dest, "mask") if s["arm"] else None}
        snow = snow_by_id.get(aid, 0.5)
        sc = {"SnowAmount": min(0.9, snow + (0.2 if s["alpha"] else 0.0)), "SnowStart": 0.5 if s["alpha"] else 0.8, "NormalStrength": 1.0 if tex["Normal"] else 0.0}
        insts[s["name"]] = mi("MI_%s_S%02d" % (vid.replace("__", "_"), k), M_FOL if s["alpha"] else M_SURF, tex, sc,
                              folder="/Game/FC/Materials/Instances/PH")
    assign(mesh, lambda slot, i: insts.get(slot) or insts.get(list(insts.keys())[min(i, len(insts) - 1)]))
    count += 1
    log("mesh", name, "tris", man["tris"], "nanite", man["tris"] > nanite_tris, "slots", len(man["slots"]))
log("PH meshes", count)
eal.save_directory("/Game/FC")
log("DONE problems=%d" % len(problems))
for p in problems: log("problem:", p)

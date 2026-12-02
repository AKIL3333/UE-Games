"""Material graph helper shared by the Unreal Python scripts (from two games' build_assets.py)."""
import unreal
at = unreal.AssetToolsHelpers.get_asset_tools(); mel = unreal.MaterialEditingLibrary; eal = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty; ST = unreal.MaterialSamplerType; TC = unreal.TextureCompressionSettings; BM = unreal.BlendMode; MSM = unreal.MaterialShadingModel
def log(*a): print("ASSETS", *a)
def ensure(path): return unreal.load_asset(path) if eal.does_asset_exist(path) else None
def new_material(path):
    folder, name = path.rsplit("/", 1)
    if eal.does_asset_exist(path):
        m = unreal.load_asset(path); mel.delete_all_material_expressions(m); return m
    return at.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
def setup(m, blend=BM.BLEND_OPAQUE, shading=MSM.MSM_DEFAULT_LIT, two_sided=False, tlm=None, clip=0.3333, dither=False):
    """every material property this pipeline touches, set explicitly on every build (a rebuilt material keeps old properties)"""
    def P(k, v):
        try: m.set_editor_property(k, v)
        except Exception as e: log("MAT_PROP_SKIP", m.get_name(), k, str(e)[:70])
    P("blend_mode", blend); P("shading_model", shading); P("two_sided", two_sided); P("tangent_space_normal", True); P("opacity_mask_clip_value", clip)
    P("used_with_skeletal_mesh", True); P("used_with_instanced_static_meshes", True); P("used_with_morph_targets", False)
    P("disable_depth_test", False); P("is_sky", False); P("use_translucency_vertex_fog", True)
    P("dither_opacity_mask", bool(dither))   # masked cards (feathers, hair): a dithered edge TSR smooths, not a stair-stepped shimmer
    if tlm is not None: P("translucency_lighting_mode", tlm)
    try: P("translucency_pass", unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF)   # never "after motion blur": it loses the depth test here
    except Exception: pass
    try: unreal.BCDevTools.set_translucency_flags(m, False, False)
    except Exception as e: log("MAT_FLAGS_SKIP", m.get_name(), str(e)[:60])
class G:
    def __init__(s, m): s.m = m; s.y = 0
    def e(s, cls, **kw):
        s.y += 110; x = mel.create_material_expression(s.m, cls, -900, s.y)
        for k, v in kw.items(): x.set_editor_property(k, v)
        return x
    def scalar(s, name, val): return s.e(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))
    def const(s, val): return s.e(unreal.MaterialExpressionConstant, r=float(val))
    def vec(s, name, val): return s.e(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*val, 1))
    def c3(s, val): return s.e(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*val, 1))
    def c2(s, a, b): return s.e(unreal.MaterialExpressionConstant2Vector, r=float(a), g=float(b))
    def tex(s, name, tex, sampler, uv=None):
        n = s.e(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=tex, sampler_type=sampler)
        if uv is not None: s.c(uv, "", n, "UVs")
        return n
    def samp(s, tex, sampler, uv=None):
        n = s.e(unreal.MaterialExpressionTextureSample, texture=tex, sampler_type=sampler)
        if uv is not None: s.c(uv, "", n, "UVs")
        return n
    def c(s, a, ao, b, bi):
        if not mel.connect_material_expressions(a, ao, b, bi): print("ASSETS CONNECT_FAILED", s.m.get_name(), a.get_class().get_name(), ao, "->", b.get_class().get_name(), bi)
    def op(s, cls, a, b, ao="", bo=""):
        n = s.e(cls)
        if isinstance(a, (int, float)): n.set_editor_property("const_a", float(a))
        else: s.c(a, ao, n, "A")
        if isinstance(b, (int, float)): n.set_editor_property("const_b", float(b))
        else: s.c(b, bo, n, "B")
        return n
    def mul(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionMultiply, a, b, ao, bo)
    def add(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionAdd, a, b, ao, bo)
    def sub(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionSubtract, a, b, ao, bo)
    def div(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionDivide, a, b, ao, bo)
    def mx(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionMax, a, b, ao, bo)
    def mn(s, a, b, ao="", bo=""): return s.op(unreal.MaterialExpressionMin, a, b, ao, bo)
    def lerp(s, a, b, al, ao="", bo="", alo=""):
        n = s.e(unreal.MaterialExpressionLinearInterpolate)
        for val, o, pin, cp in ((a, ao, "A", "const_a"), (b, bo, "B", "const_b"), (al, alo, "Alpha", "const_alpha")):
            if isinstance(val, (int, float)): n.set_editor_property(cp, float(val))
            else: s.c(val, o, n, pin)
        return n
    def sat(s, a, ao=""): n = s.e(unreal.MaterialExpressionSaturate); s.c(a, ao, n, ""); return n
    def one_minus(s, a, ao=""): n = s.e(unreal.MaterialExpressionOneMinus); s.c(a, ao, n, ""); return n
    def absv(s, a, ao=""): n = s.e(unreal.MaterialExpressionAbs); s.c(a, ao, n, ""); return n
    def frac(s, a, ao=""): n = s.e(unreal.MaterialExpressionFrac); s.c(a, ao, n, ""); return n
    def pw(s, a, p, ao=""):
        n = s.e(unreal.MaterialExpressionPower); s.c(a, ao, n, "Base")
        if isinstance(p, (int, float)): n.set_editor_property("const_exponent", float(p))
        else: s.c(p, "", n, "Exp")
        return n
    def sin(s, a): n = s.e(unreal.MaterialExpressionSine, period=6.2831853); s.c(a, "", n, ""); return n
    def cos(s, a): n = s.e(unreal.MaterialExpressionCosine, period=6.2831853); s.c(a, "", n, ""); return n
    def dot(s, a, b): n = s.e(unreal.MaterialExpressionDotProduct); s.c(a, "", n, "A"); s.c(b, "", n, "B"); return n
    def norm(s, a): n = s.e(unreal.MaterialExpressionNormalize); s.c(a, "", n, "VectorInput"); return n
    def app(s, a, b, ao="", bo=""): n = s.e(unreal.MaterialExpressionAppendVector); s.c(a, ao, n, "A"); s.c(b, bo, n, "B"); return n
    def mask(s, a, r=False, g=False, b=False, al=False, ao=""):
        if al and not (r or g or b): return s.mul(a, 1.0, ao="A")          # alpha has its own pin (the default output is RGB only)
        n = s.e(unreal.MaterialExpressionComponentMask, r=r, g=g, b=b, a=al); s.c(a, ao, n, ""); return n
    def uv(s, idx=0, u=1.0, v=1.0): return s.e(unreal.MaterialExpressionTextureCoordinate, coordinate_index=idx, u_tiling=u, v_tiling=v)
    def time(s): return s.e(unreal.MaterialExpressionTime)
    def wpos(s): return s.e(unreal.MaterialExpressionWorldPosition)
    def vcol(s): return s.e(unreal.MaterialExpressionVertexColor)
    def ndotv(s):
        """|N.V| with the pixel normal (two-sided materials flip it on back faces)"""
        return s.sat(s.dot(s.e(unreal.MaterialExpressionPixelNormalWS), s.e(unreal.MaterialExpressionCameraVectorWS)))
    def cam_dist(s):
        d = s.e(unreal.MaterialExpressionDistance); s.c(s.e(unreal.MaterialExpressionCameraPositionWS), "", d, "A"); s.c(s.wpos(), "", d, "B"); return d
    def switch(s, name, t, f, default=False):
        n = s.e(unreal.MaterialExpressionStaticSwitchParameter, parameter_name=name, default_value=default); s.c(t, "", n, "True"); s.c(f, "", n, "False"); return n
    def out(s, a, ao, prop):
        if not mel.connect_material_property(a, ao, prop): print("ASSETS OUT_FAILED", s.m.get_name(), prop)
    def done(s):
        mel.recompile_material(s.m); eal.save_loaded_asset(s.m, False)
def mi(path, parent):
    folder, name = path.rsplit("/", 1)
    a = ensure(path) or at.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(a, parent); return a
def mi_set(a, scalars=None, vectors=None, textures=None, switches=None):
    for k, v in (scalars or {}).items(): mel.set_material_instance_scalar_parameter_value(a, k, float(v))
    for k, v in (vectors or {}).items(): mel.set_material_instance_vector_parameter_value(a, k, unreal.LinearColor(*[float(x) for x in list(v)[:3]], 1))
    for k, v in (textures or {}).items():
        if v: mel.set_material_instance_texture_parameter_value(a, k, v)
    for k, v in (switches or {}).items(): mel.set_material_instance_static_switch_parameter_value(a, k, bool(v))
    mel.update_material_instance(a); eal.save_loaded_asset(a, False); return a


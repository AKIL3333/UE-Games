"""metahuman_variants.py: new MetaHuman people by script, headless, in the full Unreal editor (UE 5.6+ with the
MetaHumanCharacter plugin enabled). Run it with run_metahuman_variants.sh.
Stage 1: duplicate the plugin's presets into /Game/MH, then make new people from one preset: blend its face with
another preset's (1,397 face coefficients), set skin tone (u, v) and freckles, set height; add hair, brows, beard and a
garment colour from the plugin's wardrobe.
Stage 2: spawn the characters in a lit line-up and capture full-body and head PNGs to Saved/MHShots, then quit.
Progress goes to Saved/mh_variants.txt. Edit PRESETS, VAR and LOOK for your cast.
Known gap: in a headless preview the wardrobe (hair, garments) may not show; check them in the editor UI.
An existing /Game/MH/<name> is never replaced unless MH_OVERWRITE=1 is set (re-running this script needs it).
Allowed only where the project's rules allow MetaHuman; never reuse a face across games."""
import os, random, traceback
import unreal

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
LOG = os.path.join(PROJ, "Saved", "mh_variants.txt")
OUTDIR = os.path.join(PROJ, "Saved", "MHShots")
os.makedirs(OUTDIR, exist_ok=True)
PRE = "/MetaHumanCharacter/Optional/Presets/"
eal = unreal.EditorAssetLibrary
mhs = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)


def log(*a):
    s = " ".join(str(x) for x in a)
    unreal.log("MHVAR " + s)
    with open(LOG, "a") as f:
        f.write(s + "\n")


def dup(src, name):
    dst = "/Game/MH/" + name
    if eal.does_asset_exist(dst):
        # never delete a character silently: in a game project it may be a cast member someone has edited
        if os.environ.get("MH_OVERWRITE") != "1":
            raise RuntimeError("%s already exists; rename the variant, or set MH_OVERWRITE=1 to replace it" % dst)
        eal.delete_asset(dst)
    a = eal.duplicate_asset(PRE + src + "." + src, dst)
    if a is None:
        raise RuntimeError("duplicate failed " + src)
    return a


def edit(ch, fn):
    if not mhs.try_add_object_to_edit(ch):
        raise RuntimeError("cannot edit " + ch.get_name())
    try:
        fn(ch)
    finally:
        if mhs.is_object_added_for_editing(ch):
            mhs.remove_object_to_edit(ch)


def set_skin(ch, u, v, freckles=0.0, face_tex=None, body_tex=None):
    try:
        st = ch.get_editor_property("skin_settings")
    except Exception:
        st = unreal.MetaHumanCharacterSkinSettings()
    sk = st.skin
    sk.u, sk.v = u, v
    if face_tex is not None:
        sk.face_texture_index = face_tex
    if body_tex is not None:
        sk.body_texture_index = body_tex
    st.skin = sk
    if freckles:
        fr = st.freckles; fr.density = freckles; fr.strength = 0.5; st.freckles = fr
    mhs.commit_skin_settings(ch, st)


def set_height(ch, cm):
    cons = mhs.get_body_constraints(ch)
    m = {str(c.name).lower().replace(" ", "_"): c for c in cons}
    if "height" in m:
        m["height"].is_active = True; m["height"].target_measurement = cm
        mhs.set_body_constraints(ch, list(m.values())); mhs.commit_body_state(ch)


def face_coeffs(ch):
    out = []
    edit(ch, lambda c: out.extend(mhs.get_face_model_coefficients(c)))
    return out


def blend_face(ch, a, b, t):
    mix = [x * (1 - t) + y * t for x, y in zip(a, b)]
    mhs.set_face_model_coefficients(ch, mix)
    mhs.commit_face_state(ch)


G = "/MetaHumanCharacter/Optional/Grooms/Bindings/"
GARMENT = "/MetaHumanCharacter/Optional/Clothing/WI_DefaultGarment.WI_DefaultGarment"


def add_item(ch, slot, path, params=None):
    item = eal.load_asset(path)
    if item is None:
        log("no wardrobe item", path)
        return None
    key = ch.internal_collection.try_add_item_from_wardrobe_item(slot, item)
    sel = unreal.MetaHumanPipelineSlotSelection(slot_name=slot, selected_item=key)
    ch.internal_collection.default_instance.try_add_slot_selection(sel)
    return key, params or {}


def dress(ch, hair=None, brows=None, beard=None, shirt=None, melanin=None):
    keys = []
    if hair:
        keys.append(add_item(ch, "Hair", G + "Hair/" + hair + "." + hair, {"Melanin": melanin}))
    if brows:
        keys.append(add_item(ch, "Eyebrows", G + "Eyebrows/" + brows + "." + brows, {"Melanin": melanin}))
    if beard:
        keys.append(add_item(ch, "Beard", G + "Beards/" + beard + "." + beard, {"Melanin": melanin}))
    keys.append(add_item(ch, "Outfits", GARMENT, {"PrimaryColorShirt": shirt}))

    def f(c):
        mhs.assemble_for_preview(character=c)
        for kp in keys:
            if not kp:
                continue
            key, params = kp
            ps = c.internal_collection.default_instance.get_instance_parameters(
                item_path=unreal.MetaHumanPaletteItemPath(item_key=key))
            for prm in ps:
                v = params.get(str(prm.name))
                if v is None:
                    continue
                if isinstance(v, unreal.LinearColor):
                    prm.set_color(value=v)
                else:
                    prm.set_float(value=float(v))
    edit(ch, f)


LOOK = {  # name: hair, brows, beard, shirt colour, melanin
    "P_Ada": ("WI_Hair_M_BobStraight", "WI_Eyebrows_M_Natural", None, (0.10, 0.25, 0.45), 0.6),
    "P_Bruce": ("WI_Hair_S_BrushCut", "WI_Eyebrows_M_Thick", "WI_Beard_S_Stubble", (0.35, 0.35, 0.35), 0.5),
    "P_Etta": ("WI_Hair_S_Updo", "WI_Eyebrows_S_FlatThin", None, (0.45, 0.15, 0.20), 0.1),
    "P_Isaiah": ("WI_Hair_S_360Waves", "WI_Eyebrows_M_Dense", "WI_Goatee_S_ChinStrap", (0.75, 0.55, 0.15), 0.95),
    "P_Sookja": ("WI_Hair_S_PulledBack", "WI_Eyebrows_M_Fine", None, (0.25, 0.40, 0.30), 0.3),
    "P_Walter": ("WI_Hair_S_BaldingStubble", "WI_Eyebrows_L_Scraggly", "WI_Beard_L_Full", (0.30, 0.22, 0.15), 0.05),
    "P_Zuri": ("WI_Hair_S_Coil", "WI_Eyebrows_M_Full", None, (0.80, 0.40, 0.10), 0.95),
    "P_Mateo": ("WI_Hair_M_Layered", "WI_Eyebrows_M_Messy", "WI_Beard_M_Curly", (0.15, 0.15, 0.20), 0.8),
    "V_Ada_original": ("WI_Hair_M_BobStraight", "WI_Eyebrows_M_Natural", None, (0.10, 0.25, 0.45), 0.6),
    "V_Ada_x_Zuri": ("WI_Hair_M_TwistedBraids", "WI_Eyebrows_M_Full", None, (0.85, 0.75, 0.20), 0.95),
    "V_Ada_x_Walter": ("WI_Hair_S_HairLoss", "WI_Eyebrows_L_Shaded", None, (0.40, 0.40, 0.45), 0.1),
    "V_Ada_x_Sookja": ("WI_Hair_S_LowPonytail", "WI_Eyebrows_S_Shaded", None, (0.60, 0.10, 0.15), 0.85),
    "V_Ada_x_Bruce": ("WI_Hair_S_BuzzCut", "WI_Eyebrows_M_FlatThick", "WI_Beard_S_Uneven", (0.10, 0.35, 0.20), 0.7),
    "V_Ada_freckled_tall": ("WI_Hair_L_MessyClumps", "WI_Eyebrows_M_Swept", None, (0.90, 0.90, 0.85), 0.25),
}


PRESETS = ["Ada", "Bruce", "Etta", "Isaiah", "Sook-ja", "Walter", "Zuri", "Mateo"]
made = []
try:
    log("stage1 start")
    for p in PRESETS:
        ch = dup(p, "P_" + p.replace("-", ""))
        made.append(("presets", "P_" + p.replace("-", ""), ch))
        log("dup", p, "ok")
    # one preset (Ada) turned into five different people
    base = eal.load_asset(PRE + "Ada.Ada")
    others = {n: eal.load_asset(PRE + n + "." + n) for n in ("Zuri", "Walter", "Sook-ja", "Bruce")}
    ca = face_coeffs(base)
    cfs = {n: face_coeffs(o) for n, o in others.items()}
    log("face coefficients", len(ca))
    VAR = [  # name, face partner, blend, skin u, v, freckles, height cm
        ("V_Ada_original", None, 0.0, None, None, 0.0, None),
        ("V_Ada_x_Zuri", "Zuri", 0.5, 0.75, 0.55, 0.0, 172),
        ("V_Ada_x_Walter", "Walter", 0.45, 0.25, 0.45, 0.6, 160),
        ("V_Ada_x_Sookja", "Sook-ja", 0.5, 0.35, 0.35, 0.0, 155),
        ("V_Ada_x_Bruce", "Bruce", 0.55, 0.55, 0.65, 0.3, 185),
        ("V_Ada_freckled_tall", None, 0.0, 0.1, 0.3, 0.9, 182),
    ]
    for name, partner, t, u, v, fr, h in VAR:
        ch = dup("Ada", name)
        def f(c, partner=partner, t=t, u=u, v=v, fr=fr, h=h):
            if partner:
                blend_face(c, ca, cfs[partner], t)
            if u is not None:
                set_skin(c, u, v, fr)
            if h:
                set_height(c, h)
        try:
            edit(ch, f)
            log("variant", name, "ok")
        except Exception as e:
            log("variant", name, "FAILED", repr(e))
        made.append(("variants", name, ch))
    for _, n, ch in made:
        lk = LOOK.get(n)
        if lk:
            try:
                dress(ch, hair=lk[0], brows=lk[1], beard=lk[2], shirt=unreal.LinearColor(lk[3][0], lk[3][1], lk[3][2], 1.0), melanin=lk[4])
                log("dressed", n)
            except Exception as e:
                log("dress failed", n, repr(e))
        eal.save_loaded_asset(ch)
    log("stage1 done", len(made))
except Exception:
    log("stage1 error", traceback.format_exc())

# ---------------- stage 2: spawn, light, capture
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
spawned = {"presets": [], "variants": []}
GAP = 85.0


def spawn_all():
    for grp in ("presets", "variants"):
        items = [m for m in made if m[0] == grp]
        x0 = (grp == "variants") * 3000.0
        for i, (_, name, ch) in enumerate(items):
            try:
                ok = mhs.try_add_object_to_edit(ch)
                a = mhs.spawn_meta_human_actor(ch, False)
                x = x0 + (i - (len(items) - 1) / 2.0) * GAP
                a.set_actor_location(unreal.Vector(x, 0, 0), False, False)
                a.set_actor_rotation(unreal.Rotator(roll=0, pitch=0, yaw=180), False)
                spawned[grp].append((name, a))
                log("spawned", grp, name, a.get_name())
            except Exception as e:
                log("spawn failed", name, repr(e))


def lights():
    d = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(roll=0, pitch=-35, yaw=60))
    d.light_component.set_intensity(6.0)
    s = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
    s.light_component.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    s.light_component.set_intensity(1.0)
    s.light_component.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.25, 0.25, 0.27, 1))
    for x0 in (0.0, 3000.0):
        r = eas.spawn_actor_from_class(unreal.RectLight, unreal.Vector(x0 - 250, -400, 220), unreal.Rotator(roll=0, pitch=-15, yaw=60))
        r.light_component.set_intensity(30.0)
        r.light_component.set_editor_property("source_width", 200.0); r.light_component.set_editor_property("source_height", 200.0)


def capture(grp, tag, width=3000, height=1100, z=95.0, dist=560.0, fov=None):
    items = spawned[grp]
    if not items:
        return
    x0 = (grp == "variants") * 3000.0
    span = GAP * (len(items) - 1) + 120
    cam = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(x0, -dist, z), unreal.Rotator(roll=0, pitch=0, yaw=90))
    cc = cam.capture_component2d
    rt = unreal.RenderingLibrary.create_render_target2d(world, width, height, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
    cc.set_editor_property("ortho_width", span)
    cc.capture_scene()
    unreal.RenderingLibrary.export_render_target(world, rt, OUTDIR, f"mh_{grp}_{tag}.png")
    log("captured", grp, tag)
    return cam


def heads(grp):
    for i, (name, a) in enumerate(spawned[grp]):
        try:
            origin, ext = a.get_actor_bounds(False)
            top = origin.z + ext.z
            loc = a.get_actor_location()
            cam = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(loc.x, -150, top - 14), unreal.Rotator(roll=0, pitch=0, yaw=90))
            cc = cam.capture_component2d
            rt = unreal.RenderingLibrary.create_render_target2d(world, 480, 600, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            cc.set_editor_property("texture_target", rt)
            cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
            cc.set_editor_property("fov_angle", 16.0)
            cc.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, rt, OUTDIR, "head_%s_%d_%s.png" % (grp, i, name))
            log("head", grp, name, "top %.1f" % top)
        except Exception as e:
            log("head failed", name, repr(e))


STATE = {"t": 0, "phase": 0}


def tick(dt):
    if STATE.get("busy"):
        return          # spawning and capturing pump editor ticks themselves: never re-enter
    STATE["busy"] = True
    try:
        _tick()
    finally:
        STATE["busy"] = False


def _tick():
    STATE["t"] += 1
    try:
        if STATE["phase"] == 0:
            STATE["phase"] = -1
            spawn_all(); lights(); STATE["phase"] = 1; STATE["mark"] = STATE["t"]
        elif STATE["phase"] == 1 and STATE["t"] - STATE["mark"] > 900:   # let textures, grooms and streaming settle
            for grp in ("presets", "variants"):
                capture(grp, "full")
            STATE["phase"] = 2; STATE["mark"] = STATE["t"]
        elif STATE["phase"] == 2 and STATE["t"] - STATE["mark"] > 200:
            for grp in ("presets", "variants"):
                heads(grp)
            STATE["phase"] = 3; STATE["mark"] = STATE["t"]
        elif STATE["phase"] == 3 and STATE["t"] - STATE["mark"] > 30:
            log("MH_VARIANTS_DONE")
            unreal.unregister_slate_post_tick_callback(HANDLE)
            unreal.EditorPythonScripting.set_keep_python_script_alive(False)
            unreal.SystemLibrary.quit_editor()
    except Exception:
        log("tick error", traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(HANDLE)
        unreal.SystemLibrary.quit_editor()


unreal.EditorPythonScripting.set_keep_python_script_alive(True)   # else the startup-script runner closes the editor next frame
HANDLE = unreal.register_slate_post_tick_callback(tick)
log("tick registered")

# Setup: Rigify

## Install

Rigify ships with Blender (4.x) as a bundled add-on. Nothing to download. In a script:
```python
import addon_utils, bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("rigify", default_set=True)     # after the factory reset, which disables add-ons
```
Interactively: Edit > Preferences > Add-ons > Rigify.

Headless servers: `blender -b --factory-startup -P script.py -- args` needs no display. For renders, Cycles uses a GPU
if one is visible, otherwise the CPU.

## Verify

```bash
blender -b --factory-startup --python-expr "import addon_utils; addon_utils.enable('rigify', default_set=True); import bpy; print('RIGIFY', hasattr(bpy.ops.pose, 'rigify_generate'))"
```
It prints `RIGIFY True`.

## Into Unreal

- Export the deform skeleton only (or re-parent the `DEF-` bones into one tree first), with the mesh, as FBX or glTF.
- Rename bones if needed: no spaces, and a root bone at the origin.
- On import, check the skeleton has one root. Check the bone count is about the number of `DEF-` bones, not the full rig.
- Keep the generated `.blend` with the control rig for animating. Animations made there are baked onto the deform bones at
  export.
- Animate with `IK_Stretch` 0 on the limb parents: a stretched limb bakes bone scale, which the engine's retargeting and
  IK do not expect. Keep `pole_vector` on, so the baked elbows and knees follow the pole controls.

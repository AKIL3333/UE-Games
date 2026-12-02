# Walkthrough: a 2 M-triangle model to a game-ready mesh

1. **Clean the input** in Blender:
   - one object, real size (check the dimensions: scans are often in millimetres), sensible orientation;
   - thin open shells given thickness (Solidify) and voxel-remeshed closed;
   - floating junk deleted;
   - export as `high.obj` with its material and texture, or vertex colours.

   Keep this file: the bake reads it.
2. **Remesh:** `"$INSTANT_MESHES" -o low.obj -f 11000 -d -S 2 high.obj` for a ~45 k-face budget, even from
   millions of triangles. Count the faces of `low.obj` (`grep -c "^f "`): the pure-quad output has about 4x `-f`.
3. **Look at the wireframe** of `low.obj`. Check for even quads, edge loops following the shape, and no holes at thin
   parts. If a strap or a finger collapsed, raise `-f` or remesh that part on its own.
4. **Bake the colour:** `blender -b --factory-startup -P scripts/bake_colour.py -- high.obj low.obj out/ 2048 0.05`.
   - Pick the ray distance (last argument) at 2-5 % of the object's size.
   - For a normal map, bake the NORMAL pass (tangent space) the same way.
   - For roughness, bake the ROUGHNESS pass, or a grayscale map from the high mesh.
5. **Compare** the high mesh and `low_baked.obj` with its texture side by side, under the game's light, in a still or a
   short turntable. Look for black islands (ray too short), smears across gaps (ray too long) and seams.
6. **Into Unreal:** import `low_baked.obj` (or re-export as FBX/glTF with its UVs), and the texture as sRGB colour (the
   normal map as a normal map). Check the triangle count in the static mesh editor.
7. Keep the remesh settings (`-f`, `-S`) and the bake settings in a JSON beside the outputs, so the result can be remade.

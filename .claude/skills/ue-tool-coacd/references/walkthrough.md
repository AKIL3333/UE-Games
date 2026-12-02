# Walkthrough: a bucket that holds balls

1. **Prepare the prop:**
   `blender -b --factory-startup -P scripts/prep_props.py -- prep Bucket bucket.glb out/ 35`.
   It joins every part in world space, puts the base centre at the origin, and scales the longest side to 35 cm. It
   prints `PREP Bucket verts=... tris=... size_cm=...`. Check the size is the real one.
2. **Decompose:** `run_coacd.py out/Bucket.obj out/Bucket_hulls.obj 0.05`. For a deep container expect a few dozen hulls,
   with a hull volume well under the convex hull's (the hollow is cut out).
3. **Look at the hulls** before importing. Open `out/Bucket.blend`, import `Bucket_hulls.obj` and check:
   - the inside of the bucket is open;
   - the rim is covered;
   - no hull bridges the opening.

   If one does, lower the threshold (0.05 to 0.03) and run again. Then check by numbers:
   `check_hulls.py out/Bucket.obj out/Bucket_hulls.obj --ball <radius> --box=<inside of the bucket, metres>` must print
   `HULLS_OK` (every drawn vertex covered, every ball centre inside clear of the hulls). Run it once on the importer's
   single hull too: it must fail, which proves the check can fire.
4. **Export the collision FBX:** `prep_props.py -- ucx Bucket out/Bucket_hulls.obj out/` gives `out/Bucket_CoACD.fbx`,
   holding the mesh `Bucket_CoACD` plus `UCX_Bucket_CoACD_00..NN`.
5. **Import it into Unreal.** Open the static mesh and show its simple collision. The hulls should line the walls.
6. **Test it:** rain balls into it for 5 seconds (spawn spheres above it, physics on), then count how many stay inside its
   bounds. Do the same with the default collision, so you know the hulls made the difference.
7. **Use it:** set the prop's collision to "use simple collision as complex" only if nothing needs per-triangle traces
   against it. Otherwise keep the default, with simple collision for physics.
8. Keep `Bucket_hulls.obj` and the threshold in `RawAssets/coacd/Bucket/` (and in your cache by the mesh's sha256), so
   the hulls can be remade.

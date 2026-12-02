# Walkthrough: rig a generated character

1. **Measure the joints.** If the model came with an auto-rig, its joints are the landmarks: shoulders, elbows, wrists,
   hips, knees, ankles, neck, head. Without a rig, place them from the mesh (bounding slices at known body proportions),
   and check them in a still with markers.
2. **Fit the metarig.** Add the "human" metarig (it has fingers and palms; the "basic human" one does not) and delete its
   `face` bone and children unless you fit a face rig too. Move each metarig bone's head and tail onto the measured
   joints, fingers included (each finger's three joints and its tip; palm bones from 40 % of the way out from the wrist to
   each knuckle). `rigify_test.py` does this from the input rig's joints. Mind sides: "Left" means the character's left.
   Work out which world side that is from the rest joints, not from the name alone.
   - **Rolls:** before moving anything, store each bone's Z axis. After the fit, `align_roll` each bone to its old Z,
     turned by the character's facing (body bones) or by the turn from the metarig's hand to the source hand (hand,
     palm, finger and thumb bones; the hand's frame is wrist to middle knuckle, and the palm normal toward the thumb).
   - **Pre-bend:** an elbow or knee within 6° of straight gets moved off the line, back for an elbow and forward for a
     knee, until it bends 6°. Rigify's limbs take their bend axis and pole side from that bend.
3. **Generate** the Rigify rig. Generating gives the control rig: IK/FK limbs, spine,
   fingers and the `DEF-` bones. Turn the poles on: `pole_vector = True` on `upper_arm_parent.*` and `thigh_parent.*`;
   the pole controls are `upper_arm_ik_target.*` and `thigh_ik_target.*`. Check each sits in its limb's bend plane.
4. **Bind with proxy weights:**
   1. Copy the body. Merge by distance (importers split vertices at UV seams) and cap every open boundary loop with a fan:
      clothes, and bodies with the parts under the clothes deleted, are open shells, which a voxel remesh drops. Add a
      Remesh modifier (mode VOXEL, voxel ~0.012 m for a 1.8 m character: small enough to keep the fingers apart, large
      enough to close the gaps between shells) and apply it. This is the watertight proxy. Slim close-set fingers
      (MakeHuman) fuse at 0.012 m: the `fingers_own_skin` check fails, and 0.006 m keeps them apart.
   2. Parent the proxy to the rig with automatic weights. If bone heat fails ("failed to find solution", proxy unweighted),
      delete islands under 1 % of the proxy and islands that cannot see their nearest bone, and bind again.
   3. Parent the real mesh to the rig with **empty groups** (`ARMATURE_NAME`).
   4. On the real mesh, add a `DATA_TRANSFER` modifier from the proxy: vertex groups, nearest face interpolated. Apply it.
   5. Hide or delete the proxy.
5. **Count the unweighted vertices** (vertices with no group weight above zero). Aim for under 0.5 %. If more, use a
   smaller voxel near the hands, or a second proxy for loose parts (hair, accessories), weighted to the head or the
   nearest bone.
6. **Pose tests:** set `IK_FK = 1.0` on `upper_arm_parent.*` and `thigh_parent.*`. Pose arms up, a deep elbow and knee
   bend, and a squat by world-space bone directions. Render each next to the old rig if there is one. Look at hips,
   knees, shoulders and armpits.
7. **Check the IK and the fingers:** move each hand and foot IK control along a path (forward, high, across the chest, out,
   overhead; for feet forward, knee up, out, back) with `IK_Stretch` 0, and log each elbow's and knee's swivel about the
   limb's line. Halving the step size must halve the worst swivel step; a flip does not shrink. Curl each finger with its
   master control (scale Y down, rotate about X): every joint must bend toward the palm (measure the bend about the hand's
   curl axis, not where the tip goes), and the thumb tip must move across the palm.
8. **Export for the engine:** one deform tree (setup.md, "Into Unreal"). Import and play a library clip, or a keyed test
   clip, to confirm the skinning in the engine.
   **A character that already plays clips on its own skeleton** (MakeHuman/MPFB, Manny, Mixamo): don't export Rigify's
   skeleton. `scripts/rigify_to_skeleton.py` puts the proxy weights onto the character's own bones (each DEF bone summed
   into the game bone it was fitted on; each vertex from the nearest point on Rigify's body), optionally with a forearm
   twist bone per arm, and exports skin and clothes opaque. Import it over the old mesh's skeleton and play every clip the
   game uses on it.

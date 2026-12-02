# Physics notes: Chaos bodies, chains, grounded placement and scripted physics

Lessons from test builds that replaced scripted motion with physics (rims that crumble, a rope bridge, a pushed block,
loose holds, crates and barrels, a pendulum trap, drums, a crane magnet) and from one that scripted its own rigid bodies.
For hit reactions on characters see `ue-tool-physics-control`; for collision hulls on concave props, `ue-tool-coacd`.

Contents
1. Rigid bodies instead of scripted motion
2. Chaos chains: rope bridges and plank decks
3. Grounded placement and collision audits
4. Scripted rigid bodies (no engine physics)
5. Costs measured

## 1. Rigid bodies instead of scripted motion

- Real masses and CoACD hulls on every loose prop: a 380 kg block pushed in surges against friction, crags of granite's
  mass bouncing down the real face, a 900 kg pendulum striking 1.1 t drums. Each read better than its scripted version,
  and the beats still landed on time.
- The prop with a mouth, ring, hole or hollow is the biggest visible win in every test: with CoACD hulls the
  balls went in; with the importer's single hull they stopped on an invisible lid. Use `ue-tool-coacd` and its
  `check_hulls.py` on every such prop.
- A carried prop can stay a simulated body that collides: a Physics Control control from the pelvis to the prop, its
  target moved along the lift and carry paths. After letting go, let it meet the carrier's capsule again only once they
  are apart (a let-go plank ran through the capsule's edge and the solver threw it off the stack).
- Throws: bake the clip's hand path in the engine; speed the clip's clock up round the release (×1.6-2.6) so the hand
  reaches the launch speed; launch from where the drawn hand is, with drag, backspin (Magnus) and the ball's real mass
  and size. A strike launches when the foot's collision body reaches the ball, not by script at a distance.

## 2. Chaos chains: rope bridges and plank decks

- Switch **joint projection** and **shock propagation** off. With them on, a 116-plank chain blew up in 2 s (planks at
  500-2000 m/s, then a NaN impulse).
- ~32 position iterations with 120 Hz sub-stepping. At the default 8 the chain hung 3 m below plan; at 32, 1.2 m below.
- No extra light "rope link" bodies on the same joints: they made Chaos produce NaN.
- Switch base-velocity impart off on the walker, or leaving a whipping plank throws them metres.
- Keep holes short: every third plank stays lashed, and the far end holds.

## 3. Grounded placement and collision audits

- Stand things on the drawn ground's own height grid, not on traces at level start: freshly imported meshes often have
  no cooked collision yet, and traces silently miss. If you trace, log the hit rate (`pcg-notes.md`).
- **Audit every placed static mesh's collision.** A kit without complex collision kept one convex hull that turned four
  posts 38 m apart into a wall. List each placed mesh with its collision kind (simple, complex-as-simple, hull count)
  and look for any single hull spanning gaps.
- Place climbers and holds off a scan's most protruding point: capsules find pockets behind scanned overhangs.
- Scatter checks in `ue-procedural-generation` test centre points only. Add footprint tests: overlaps between kinds
  (rocks inside shrubs), props hanging over slopes (lowest-ground seating, `pcg-notes.md`), and footprints in the
  walking corridor. In one test, even with Poisson spacing per kind, the scatter left 16 overlaps between kinds, 34
  plants inside rocks and 12 % of props hanging over a slope: centre-point checks cannot see them.

## 4. Scripted rigid bodies (no engine physics)

A deterministic integrator of our own also delivered a complete physics puzzle: fixed 240 Hz sub-steps, boxes and
cylinders sampled as surface points (a rolling cylinder meets the ground at its exact lowest rim point), impulses with
friction and restitution, sleeping and waking. It is cheap and the same on every run, but every behaviour is ours to get
right. Traps:

- Wake sleeping bodies before solving a contact: a woken sleeper counted as infinite mass for that sub-step.
- Test footprints on the two axes nearest the horizontal: a lying drum tested in its own axes became an endless wall.
- Separate frictional stacks with a small pop when hit, or they move as one block.
- Hold every clip and asset in a `UPROPERTY` (garbage collection freed plain-struct clips after about a minute).

Code: `scripts/reference/physics/WNBodies.h/.cpp`.

## 5. Costs measured

| Scene | Game-thread frame | Breakdown |
|---|---|---|
| 23 characters with Physics Control | 16.3 ms (10.4 without) | Physics Control ≈ 6 ms: controls 3.7, blending 2.0, Chaos 1.0 |
| One hero, Physics Control, the movement component, CoACD props | 9.0 ms | Physics Control 0.31 ms, movement component 0.17, skinned mesh 0.11: the frame was the renderer's |

Take one Insights trace before showing a build (`ue-tool-unreal-insights`).

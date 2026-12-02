# Using the PCG skills in a seeded, filmed game

`ue-procedural-generation` and `ue5-pcg-building` are unmodified copies of outside skills (see their `SOURCE.md`). They
are written for open, streamed worlds. These notes adapt them to games that are built in C++, use one seed per run, and
are judged from a recorded film. Where these notes and those skills disagree, these notes reflect the project rules.

## Generate once, seeded

- Build the graph in C++ at load and run it once with `GenerateLocal`, from the run's seed. The skills prefer
  runtime-scheduled generation (`GenerateAtRuntime`, radii, a scheduling policy). That suits streaming, but a fixed seed
  must always give the same level, and a bot's route or a film must not change between takes.
- **A graph needs no asset.** Build it in C++: `AddNodeOfType` for each node, the Create Points node's
  `PointsToCreate`, the Static Mesh Spawner's weighted mesh list filled in code, `AddEdge`, then `SetGraphLocal` and
  `GenerateLocal(true)` on a component set to `GenerateOnDemand`. It generates in `-game` and under the Movie Render
  Queue (`BuildIgloos()` in the reference code below).
- **Prove it is deterministic**: run the same settings several times and compare the counts at each stage.
- Custom C++ PCG nodes are fine for the game-specific steps (candidate points from the level layout, mesh choice per
  kind, facade segments). Keep the built-in nodes for the generic steps (density filter, transform, pruning, spawner,
  subdivide segment) so their behaviour is documented.

## Scatter (rocks, scrub, debris, cloth lines)

Order: candidate points, then filters, then transform, then prune, then the spawner, with attributes choosing the mesh.

| Step | Node | Notes |
|---|---|---|
| Candidates | custom node | A grid kept off streets, buildings and play paths. Each point carries a kind and a density |
| Filter | Density Filter | e.g. keep 0.5-1 |
| Transform | Transform Points | random yaw, scale range per kind |
| Prune | Self Pruning, LargeToSmall | nothing overlaps; big pieces win |
| Mesh | custom node or attribute selector | weighted mesh per kind |
| Spawn | Static Mesh Spawner, mesh selector by attribute | instances, not actors |

Traps:
- **Library meshes often have off-centre pivots.** Re-centre each one (bounds centre on X and Y, base on Z) before it is
  placed, or rotation swings it off its point.
- **Pieces float on slopes.** Sample the ground at several points under the piece's footprint and seat it on the
  lowest, not on the centre sample. Give each kind a slope limit too: wide big-leaf plants only on near-flat ground
  (up-normal >= ~0.86), trees >= ~0.8, rocks anywhere.
- **Spacing checks see centre points only.** Poisson spacing per kind still left overlaps between kinds (plants inside
  rocks), props hanging over slopes and pieces in the walking corridor. Test footprints: each piece's bounds against
  the others', against the corridor, and against the ground under its corners (`physics-notes.md` §3).
- **Line traces against the terrain miss at `BeginPlay`** (nothing lands on the ground). Have the terrain script also
  write its height grid as C++ (or a data file) and look heights up bilinearly: faster, and the same on every run.
- **Runtime procedural meshes get no distance fields**, so Lumen lights them poorly. Build the terrain as a static mesh
  by script (Blender) and import it.
- **Unreal's FBX import mirrors Y.** A terrain exported as-is lands mirrored against the height grid the scatter uses,
  so plants float on one side and sink on the other. Export world-placed geometry pre-mirrored (y negated, faces
  re-wound), or use GLB, and check one asymmetric feature in the game. Blender FBX in metres also comes in 100x too
  small unless the import scale is 100.
- **In `-game` the asset registry has not finished scanning at `BeginPlay`**: call `ScanPathsSynchronous` on the mesh
  folders before looking up variants, or none are found.
- **Keep scatter out of the camera's path**, with a clearance per kind from the filmed or played camera path, and let
  particles (snow, ash, leaves) within ~1.2 m of the lens shrink to nothing, or one fills the frame.
- **Heavy scanned trees** (1-2 M triangles) rendered fine as Nanite meshes in instanced components in a Movie Render
  Queue film; their cost during play has not been measured.
- **Pieces too small to read from the play camera.** Judge scale ranges from the game camera, not the editor.
- **Things near the camera fill the lens** (cloth panels, banners). Give the camera collision against them, and a
  dither fade near the lens.
- **Add a debug view.** A switch that swaps the meshes for coloured point markers (one colour per kind) proves the graph,
  next to the normal view.

## Buildings (Shape Grammar)

Flow: footprints, then facade segments, then grammar, then module meshes, then the spawner.

- One segment point per facade per floor, each carrying its grammar string. Use the built-in **Subdivide Segment** with
  `GrammarSelection`.
- Example rules (D door, G shopfront, W window, B balcony, T parapet, S and U scalable fillers):

  | Row | Grammar |
  |---|---|
  | street ground floor | `[{D:3,G:2,W:1}]*,S` |
  | upper floors | `[W,B]*,S` |
  | side walls | `[{W:2,S:1}]*,S` |
  | parapets | `[T]*,U` |

- Add corner piers, plinths and roofs from a second output pin, not from the grammar.
- Spawn the modules **with collision**, so the camera's collision keeps it out of walls.
- **Moving parts (shutters, doors) can stay instances.** Read their transforms back from the graph's output once, and
  move the instances from C++. That keeps them cheap; the skill's Spawn Actor path is for parts that need their own
  state and logic.

Traps:
- **Blender modules come into Unreal mirrored** on one axis. Check one asymmetric module (a door off-centre) in the
  game before building the kit.
- **Hinged parts rotate about the wrong pivot** unless the module's origin sits on the hinge line.
- **Leaning courses leave gaps** (domes, arches, igloos): stacked by height, the courses stop touching where the
  pieces lean in. Step each course along the profile's arc length, standing on the profile's tangent, with a slight
  overlap.
- **A grid pattern on blocks is a UV problem, not PCG**: a texture repeating on every small polygon of a block mesh.
  Unwrap each whole side once.
- **Door and window openings read as flat glowing planes** if the opening is a single emissive quad. Give them depth
  (a recessed back face) and a dimmer interior.

## Reference code

`scripts/reference/environment/` holds one environment built entirely in C++, with a README mapping each file to the
skill it illustrates:
- a runtime PCG graph and a custom grammar node;
- terrain with a height grid written as C++, and Poisson scatter with keep-outs and camera clearance;
- spline-mesh bridges and vines;
- deterministic snowfall;
- the Movie Render Queue started from game code.

## Proof for a review

For each graph, three stills from the same seed: the inputs (footprints or candidate points), the grammar strip or the
marker view, and the finished result. Log the counts at each stage (candidates, kept, placed; segments, modules per
symbol), so a change in the seed or the rules shows as numbers.

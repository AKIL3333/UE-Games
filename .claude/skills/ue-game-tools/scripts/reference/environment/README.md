# Reference: one environment built by code (UE 5.8)

The working code of one environment, to read and adapt; it is not a drop-in module. It built a 30 s snowy-forest film
(terrain with a ravine, a rope bridge, an igloo camp, scatter, vines, snowfall) entirely in C++ at `BeginPlay`, and
filmed it with the Movie Render Queue on Linux (Vulkan, RTX 4090). It used Lumen GI and reflections, Nanite for the
heavy trees, and virtual shadow maps.

What to know before copying:
- Class prefix `FC`, log category `LogFC` (defined in `FCWorld.cpp`), log tags `FC_EVENT` and `FC_PROBLEM`.
- `MYGAME_API` stands for your module's API macro.
- Two generated headers are not included:
  - `FCPlanData.h`: every number (seed, igloo centres, scatter sets, lights), written from `plan.json` by the game's
    `plan.py`;
  - `FCHeightData.h/.cpp`: the terrain's height grid, written by `terrain_blender.py`.
- Module dependencies (`Build.cs`): `Core`, `CoreUObject`, `Engine`, `PCG`, `ProceduralMeshComponent`, `AssetRegistry`,
  `LevelSequence`, `MovieScene`, `MovieRenderPipelineCore`, `MovieRenderPipelineRenderPasses`,
  `MovieRenderPipelineSettings`, `CinematicCamera`.

| File | Shows | Skill it illustrates |
|---|---|---|
| `FCWorld.cpp` `BuildIgloos()` | A PCG graph built entirely in C++ at runtime, with no graph asset: `AddNodeOfType` for CreatePoints -> a custom node -> StaticMeshSpawner; a weighted mesh list filled in code; `AddEdge`; `SetGraphLocal`; `GenerateLocal(true)` on a `GenerateOnDemand` component. It generated in `-game` and under the Movie Render Queue | `ue5-pcg-building`, [pcg-notes.md](../../../references/pcg-notes.md) |
| `FCIglooGrammar.h/.cpp` | A custom PCG node (the "grammar" stage): points in, block points out, each block seeded from (structure, course, index), so the mesh choice is deterministic. Courses walk the dome profile by arc length, so leaning courses still touch | `ue5-pcg-building` |
| `FCWorld.cpp` `HeightAt()`, `GroundAt()` | Ground queries from the baked height grid (bilinear), with no physics traces | `ue-procedural-generation`, pcg-notes.md |
| `FCWorld.cpp` `BuildScatter()` | Seeded Poisson-disc scatter in rings, with: keep-out zones; a clearance from the camera path; a slope limit per kind; each piece seated on the lowest ground under its footprint; one ISM per mesh variant | `ue-procedural-generation` |
| `FCWorld.cpp` `AddRope()`, `BuildBridge()`, `BuildLianas()` | Spline meshes: rope rails, catenary planks, sagging vines between canopy points | `ue-procedural-generation` |
| `FCWorld.cpp` `Variants()` | `ScanPathsSynchronous` before looking up assets in `-game` (the registry has not finished scanning at `BeginPlay`) | pcg-notes.md |
| `FCSnowfall.h/.cpp` | 9,000 flakes in one ISM, in a box that follows the camera. Each position is a pure function of world time, so every render gives the same snow; flakes within 1.2 m of the lens shrink to nothing | `ue-procedural-generation` |
| `FCGameMode.h/.cpp` | The Movie Render Queue started from game code (`-fcrender=<dir>`): `AllocateJob`, output, anti-aliasing (temporal samples), game overrides, PNG output, `RenderJob` | `ue-tool-frame-exact-filming` |
| `terrain_blender.py` | A seeded fractal-noise heightfield with a ravine, flat shelves and landings. It writes the same height grid as C++ for `HeightAt()`, and exports the FBX pre-mirrored in Y with faces re-wound (Unreal's FBX import mirrors Y). It also prints camera-key clearances | `ue-procedural-generation` |
| `ue_import.py` | Editor Python that: builds master materials with a world-projected snow layer driven by the up-facing normal, so one Material Maker export covers every mesh; clamps roughness floors (foliage 0.55, snow 0.78); imports bakes under a content-hash name, so a re-bake is never hidden by the old asset | `ue-tool-material-maker`, `ue-asset-modifier` |
| `mm_make.py` | Material Maker examples recoloured to a palette and reshaped (scale, stretch, bevel, warp) by editing the `.ptex` JSON | `ue-tool-material-maker` |
| `fc_audio.py` | A Surge XT sound bed in layers. Wind is made from a noise patch with two low-pass filters crossfaded by a slow gust curve, filtered over the whole signal (not in slices, which clicked at the joins) | `ue-tool-surge-xt` |

Its known faults, so they are not copied:
- **The trees read as a broadleaf grove, not a jungle.** The library had no palms or tree ferns, and the big-leaf plants
  sat behind the canopy on the camera's path.
- **The fire pit has no flames or smoke.**
- **The fresh-snow surface is faceted when seen close.**

# Approaches that look reasonable and fail

Each line is something that seems right, what goes wrong, and what to do instead. The tool skills explain each in more
detail.

## Hands, grips and IK (`ue-tool-control-rig-grips`)

The Full Body IK rows hold where PBIK is still used: the first-person path in `references/pbik-direct.md` of that skill.

| Looks reasonable | What happens | Do instead |
|---|---|---|
| A starter kit's grip (one clip's fist IK'd onto a handle or a socket) | Fingers through the bowl, a claw on the chopsticks, the wrist wrung round | The grips recipe, proved on the game's own character |
| Full Body IK for an arm near the body | No pole: the elbow tucks into the chest | Two Bone IK with a collision-aware pole, inside `ArmLimits` |
| Per-finger IK to wrap targets | Landed 1.3-7 cm off reachable targets, back inside the object | FK from `GripHand::Locals` |
| Re-writing the grip solver inside the game | It read "touching within 0.3 mm" while the real skin was 1-2.7 cm off | `GripHand` and `ArmLimits` as they are, behind a thin wrapper |
| Fingertip effectors in the same FBIK solve as the hand | The arm fights the fingers; the hand twists, the skin tears | Two stages: the body with the hand effector only, then one solve per finger |
| Rooting each finger solve at its knuckle | The knuckle is pinned and cannot bend | Root each finger solve at the hand bone |
| A low iteration count for finger solves (~40) | PBIK carries state between frames and converges over about a second, so joints dip into the object after the close | ~400 iterations for finger solves |
| `pull_chain_alpha` 1 on the hand effector | The whole torso twists to turn the palm | 0 |
| Control Rig controls parented to the hand bone | They are read before the body solve moves the hand | Hand-local controls multiplied by a Get of the hand bone inside the graph |
| An elbow effector next to the hand effector | It pins the elbow where it hangs; the hand falls short | Hand effector only, plus joint limits and a preferred elbow angle |
| Fingertip targets only | Middle joints bend into the object | Targets for every joint, wrapped round the object |
| Rebuilding the held object's place from the fingertips every frame | The object swings back and forth frame to frame (reads as flicker) | Fix the hold relative to the hand bone at the moment of the grab |
| A runtime finger solve that also places the held object | Feedback: placement moves the fingers, which move the placement | A fixed grip pose designed offline |
| A tip-to-pad pinch for a first-person hand | The thumb is hidden behind the hand; the object seems to hang off a knuckle | A lateral (key) pinch with the thumb side turned toward the camera |
| Assuming fingers bend about local X | On many rigs that only twists the finger along its length | Measure the bend axis on the rig first |

## Physics (`ue-tool-physics-control`, `ue-tool-coacd`, `ue-tool-unreal-insights`)

| Looks reasonable | What happens | Do instead |
|---|---|---|
| Very stiff Physics Control strengths "to be safe" | Looks like plain animation and jitters on contact | Start from the firm preset |
| Legs simulated with the upper body | Characters skate and sink | Legs and pelvis kinematic |
| An impulse in the frame the control component is created | It hits a still-kinematic body and does nothing | Apply it once the body reports it is simulating |
| Trusting the importer to make a physics asset | Some import paths make none, or none on the legs | Create it by script and check its bodies |
| The engine's auto-convex from a commandlet | It refuses to run | CoACD, or the full editor with `-ExecutePythonScript` |
| Sending hulls as a separate file | They are ignored | `UCX_<MeshName>_NN` meshes inside the same FBX |

## Assets (`ue-tool-rigify`, `ue-tool-instant-meshes`, `ue-tool-material-maker`)

| Looks reasonable | What happens | Do instead |
|---|---|---|
| Blender's automatic weights straight on a generated mesh | Unweighted vertices and tearing at hips and knees (overlapping shells) | Proxy weights: weight a voxel-remeshed copy, copy them back with Data Transfer |
| Exporting a Rigify rig as generated | The deform bones form many separate trees | Re-parent the deform bones into one tree first |
| Instant Meshes `-f` as the final face count | The default pure-quad output has about 4x as many faces | Pass a quarter of the budget; `-D` (quad-dominant) lands near `-f` but adds triangles and pentagons |
| Remeshing a thin open shell (a bell, a cloth, a leaf) | Instant Meshes tears holes in it | Solidify it and voxel-remesh it first |
| Trusting a scan's size | Scans often come in millimetres: 100-1000x too small | Check the dimensions, scale to metres, re-export (glb) before remeshing |
| Material Maker under Xvfb on a server | It crashes (it needs a GPU-backed display) | A desktop machine, or a real X server on the server's GPU |
| Counting on the Material Maker command-line export | On some machines it crashes every time, even where it worked before | Try it first; keep the in-app export fallback ready (the skill's setup) |
| Editing a graph by hand in the editor, as an agent | An agent cannot drive the graph editor | Edit the `.ptex` (JSON) by script: `mm_edit.py` |
| Trusting a first-pass material because the graph looks right | It reads as another material on a tile (earth as wood, glass as scales) | Name what each tile on the lit sheet looks like before using it |
| Changing a Material Maker seed for variants | Results are nearly identical | Edit colours, shapes and scale |
| The first file of a Material Maker batch export | It can lose a load race and not export | Put a throwaway file first |

## Sound (`ue-tool-surge-xt`)

| Looks reasonable | What happens | Do instead |
|---|---|---|
| Playing notes right after loading a Surge patch | The old patch, or silence | Render ~1 s of silence first |
| Trusting a patch by its name | Some patches crackle in every render | Run the crackle check on every render |
| Short ambience loops with sparse noise drips | They sound like a crackling record under a quiet mix | Long, smooth beds (40 s+); no sparse drips |
| Matching a new sound to an old one by peak level | A smooth sound at the same peak plays much louder | Match loudness (LUFS) |
| Scripting Audacity from an agent | Works, but dialogs, display and single-instance locks make it brittle | Master in Python; keep Audacity for editing by ear |
| Normalising with a dynamic loudness filter (ffmpeg `loudnorm` default mode) | It rides the gain inside the sound and adds clicks | Measure, then one linear gain (`master.py`) |
| Loudness-matching very short sounds | Under ~0.4 s they measure -inf LUFS | Level them by peak (`master.py` does) |
| Leaving a patch's noise oscillator up | The usual source of the crackle bursts that remain | Mute or lower the noise, or a zero-phase low-pass on the render |
| Passing plain numbers or names to Surge parameters | Many only take listed strings ('LP 12 dB', '3 voices') | `surge_params.py` `set_param()` maps numbers to the nearest listed value |
| A generative music model for a calm score | It adds plucks and bell-like dings; players hear a bell ringing throughout | Compose note by note with soft-attack pads; check with `ping.py` |

## Profiling and filming (`ue-tool-unreal-insights`, `ue-tool-frame-exact-filming`)

| Looks reasonable | What happens | Do instead |
|---|---|---|
| Tracing with every Insights channel | The trace slows the game so much it measures a different game | Light channels only: `cpu,gpu,frame,animation,bookmark` |
| Running the Insights CLI headless without a display | It exits with no output | `xvfb-run -a` |
| A sleep-only frame cap on a busy GPU | Frames still skip | Wait for the GPU to go idle, then sleep, every frame |
| A conditional sleep ("only when the frame was fast") | The frame after a hitch flashes by unseen | Sleep every frame |
| Taking the sound from the capped run | It is slowed down and broken | A separate real-time take of the same deterministic run |

## Tools that are out of scope for an automated pipeline

Tools that need a person to film or photograph something are not covered here: markerless motion capture (e.g.
FreeMoCap) and photogrammetry (e.g. Meshroom). An agent cannot produce their input. Use library motion clips and library
or generated models instead.

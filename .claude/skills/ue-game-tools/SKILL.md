---
name: ue-game-tools
description: >-
  Index of the upgrade tools for building Unreal Engine 5 games, and how to choose them: which tool fixes which fault
  the default way shows on camera, when to use it, when to skip it, what it costs, and where its own skill is. Tools:
  Control Rig hand grips, Physics Control, CoACD collision, Rigify, Instant Meshes, Material Maker, Surge
  XT sound (with crackle, click and ding checks), Unreal Insights / Animation Insights / Chaos Visual Debugger,
  frame-exact filming, and where the PCG skills (scatter, buildings) fit. Also holds the shared setup (tools folder,
  Python venv, engine plugins, licences) and an install script. Use it when planning a game's tool list, when unsure which tool a problem needs, or before setting up any of
  them on a new machine.
---

# Upgrade tools for UE 5 games: the index

The default way of building a game is still the default: library models and animation clips, scanned surfaces, recorded
sounds, Two Bone IK reaches. Each tool below is an **upgrade** that fixes one weakness the default way shows on camera.

| Tool | Fixes | Its skill |
|---|---|---|
| Control Rig grips (measured hand, fingers closed onto their real skin, Two Bone IK arm with a collision-aware pole, a person's joint ranges) | hands that pass through or hover by what they hold; a starter kit's one-pose fist; a palm turned outward or a twisted wrist; an arm through the body; two hands knotted; a thumb that never helps a pickup | `ue-tool-control-rig-grips` (after `ue-tool-rigify`) |
| Physics Control | characters that ignore hits and pushes (statues); animals: hits only | `ue-tool-physics-control` |
| CoACD | props with a mouth, ring, hole or hollow that balls stop on or fall through (goals, pails, hoops, tyres, crates) | `ue-tool-coacd` |
| Locomotion layer (speed caps on the clips, foot lock, ground fit, root motion sources, custom modes; animals in our own code; per-frame motion checks) | feet that skate, bodies that jitter or glide, actions that stop dead, animals that strafe, float or shake | `ue-character-locomotion` (+ `ue-character-movement`) |
| Chaos bodies, chains and scripted physics | scripted set pieces that should topple, swing or collapse; rope bridges that explode; posts that act as walls | [references/physics-notes.md](references/physics-notes.md) |
| Rigify | every character whose hands are seen holding or doing things (weights back on its own skeleton; a MetaHuman keeps its own unless its hands fail the grips bench), generated or odd characters with no usable rig, a tearing auto-rig, fingers that fuse or bend backward | `ue-tool-rigify` |
| Instant Meshes | meshes far over their triangle budget | `ue-tool-instant-meshes` |
| Material Maker | surfaces no scan library has; stylised looks; families of variants | `ue-tool-material-maker` |
| Surge XT (+ crackle and click checks, Audacity) | synthetic sounds no recording gives; crackly or dropped-out audio | `ue-tool-surge-xt` |
| Unreal Insights, Animation Insights, Chaos Visual Debugger (+ headless readers that turn pose and physics traces into CSV) | unknown frame costs; pose bugs (foot slide, blend pops); physics bugs | `ue-tool-unreal-insights` |
| Frame-exact filming | judder and repeated frames in a recording that are not in the game | `ue-tool-frame-exact-filming` |
| Clip checks (cut reasons, exposure, camera jumps, pass-through, focus, look colour; `run_all.sh`) | cuts with no game reason, flashes, camera pops, dead racks: faults stills miss | `ue-visual-quality` `scripts/checks/` (the game writes the clip logs from its first build) |
| PCG Framework (scatter) | hand-placed or C++-loop dressing: overlaps, floating rocks, no debug view | `ue-procedural-generation` + [references/pcg-notes.md](references/pcg-notes.md) |
| PCG + Shape Grammar (buildings) | hand-placed facades with no rhythm; one-off buildings | `ue5-pcg-building` + [references/pcg-notes.md](references/pcg-notes.md) |
| Asset plan (game profile, a source and a modification per asset, checked) | assets chosen by habit rather than for the game; sources that clash with the style; stock pieces in close-ups | `ue-game-asset-plan` |
| Asset sources catalogue + fetch scripts | assets that look stock or generic; "where do I get X"; licence doubts | `ue-asset-sources` |
| Asset modifier (restyle, weather, reshape, voxel/low-poly/outline, budgets, variant families) | stock library props seen close; untextured scans and prints; one prop needed in many looks | `ue-asset-modifier` |

## Choosing: game part, default, upgrade

| Game part | Default way | Upgrade when | Skip when |
|---|---|---|---|
| A hand holds, picks up, carries or presents something | A starter kit's grip (a fist IK'd onto a handle), or Two Bone IK + a library hand pose + the object at a fixed offset: a fail on camera, not a fallback | The hand is over ~150 px tall on screen, or the grip itself matters (a handle, a seam, a ring, a key); Rigify weights on the character first | Wide shots only; mitten gloves; a fist is the intended look |
| An arm reaches across a table, leans on a rail | Two Bone IK per limb | The shoulder and spine should share the reach | One limb in easy reach |
| A character is hit, pushed, brushes past things | A hit clip or nothing | Anything touches the cast during play | Nothing touches them; snappy canned reactions are the look; many reacting at once |
| A prop is hollow, thrown, holds things, is sat in | Engine auto convex collision | Anything with a mouth, ring, hole or hollow; seats, carts, barrels, boats | Static scenery; box-like props |
| A person walks, runs, pushes, climbs or acts on camera | The movement component and clips at a guessed speed | Always: speed caps on the clips' own speeds, foot lock, ground fit; root motion sources for actions | Nobody moves on screen |
| A four-legged animal moves on camera | The movement component and Physics Control | Always: our own steering, gait and planted paws | Animals only seen still or far |
| A generated character must be hand-animated | Its auto-rig | No working rig, or the rig tears in deep poses | It only plays library clips on a working rig |
| A character whose hands are seen holding, eating or gesturing | Its own weights as shipped | Always: Rigify's proxy weights put back on its own skeleton (`rigify_to_skeleton.py`), so every clip still plays. A MetaHuman keeps its own skinning unless its hands fail the grips bench | Background people whose hands are a few dozen pixels |
| A mesh far over budget | Decimate | It is seen close or deforms | Already under budget |
| A surface no scan library has | Scanned PBR sets | Painted, toon, sci-fi, patterned, or many variants | A scan fits |
| A prop the camera dwells on | A library model as downloaded | It comes from a stock library, has no colour, or the game needs several looks of it | Background props seen briefly |
| UI, sci-fi, drone, radio, alarm sounds | Recordings layered by script | The sound is synthetic by nature | Natural sounds: steps, water, wood, voices |
| Frame rate, hitches | Log lines | Once before showing a build; any frame-rate problem | Nothing changed since the last trace |
| A film where motion must be judged | Real-time screen recording | The GPU is shared or the game cannot hold its frame rate | The game already writes every fixed-step frame offscreen (prove it with the marker), or the recording already has ~94 %+ unique frames |
| Rocks, scrub, debris, cloth lines over a whole level | Hand placement or a C++ scatter loop | Hundreds of pieces, or overlaps and floating pieces show | A few hand-set pieces |
| A town or a street of buildings | Hand-placed kit pieces | More than a few buildings, or facades must vary by rule | One hero building |
| A calm score or ambience | Recorded loops or a generative music model | The score must hold one key and mood, or players hear pings | A licensed track already fits |

**Best value first**, when you must choose: CoACD, then Instant Meshes, Surge XT, Unreal Insights, Physics Control,
the Control Rig grip, Material Maker, and Rigify. Nothing else fixes hands, so any hold the camera sees keeps the grip.

## Rules for using the tools well

1. **Every tool answers a concrete need.** Start from the game's asset plan (`ue-game-asset-plan`). Write the game's
   needs as one production problem per line ("the hero lifts a
   lantern in close-up", "crates the player throws"). Match each line against the table. A tool that answers no line
   stays out.
2. **Do not skip a tool the game plainly needs.** If a part of the game shows the fault a tool fixes, use the tool.
   Skip it only with a measured reason written down ("the hand is under 50 px in every shot", "nothing touches the
   cast").
3. **Write a Tools line in the game's plan**: each tool switched on and the need it answers, plus each tool skipped and
   why. Example: `Tools: Control Rig grip (lantern close-up); CoACD (thrown crates); Surge XT (radio static and UI).
   Skipped: Physics Control (nothing touches the cast).`
4. **Long jobs in the background.** Remesh batches, bakes and sound renders run in the background with their own logs.
5. **Done means measured.** Each tool skill ends with a "Done when" list. Check it with numbers and a look at the result
   on screen, not by "it looks fine".
6. **Prove a check on the old way first.** Run a measurement on the default version too. Then its improvement means
   something, and you know the check can fire.
7. **Judge what the camera sees.** A grip can be geometrically right and still look wrong from the play camera (a thumb
   hidden behind the hand). Look at magnified stills from the real game camera as well as the numbers.
8. **Reuse the scripts.** Copy a tool's script into the game's own `Tools/` folder and adapt it there, so the game keeps
   the exact script that made its files.
9. **The project's own rules win.** When a skill's advice conflicts with the project's CLAUDE.md or brief (a fixed
   seed, how assets are made, which patches or presets are allowed), follow the project and write the conflict and the
   choice in the game's notes.
10. **Prove it ran.** Log one line the first time each tool's output spawns or plays (`<TAG>_TOOL tool=<name>
    asset=<id>`), and check the final film's log has every tool on the Tools line.

## When each tool comes into a build

1. **Planning:** the Tools line. Start slow jobs at once.
2. **Gathering assets:** CoACD on each prop as it arrives; Instant Meshes on anything over budget; Surge renders;
   Material Maker exports.
3. **Core game:** Physics Control goes in with the character code. The grip rig is built by script as soon as the
   character and the held object exist.
4. **Look pass:** remeshed models and new surfaces replace stand-ins.
5. **Feel pass:** tune hit strengths and grip timing against their measurements.
6. **Before showing a build:** one Insights trace, and a frame-exact film if the GPU is shared. Use Chaos VD and
   Animation Insights only when a bug calls for them.

## Reference files

- [references/common-setup.md](references/common-setup.md): the shared tools folder, the Python venv, engine plugins
  and modules, folder layout and caching, running jobs on a remote Linux build server, licences.
- [references/avoid.md](references/avoid.md): approaches that look reasonable and fail, for every tool.
- [references/pcg-notes.md](references/pcg-notes.md): using the two PCG skills in a seeded, filmed game.
- [references/physics-notes.md](references/physics-notes.md): rigid bodies instead of scripted motion, Chaos chains,
  grounded placement and collision audits, scripted rigid bodies, measured costs.
- [scripts/install_tools.sh](scripts/install_tools.sh): installs every external tool in user space on Linux: Blender with MPFB
  and Sapling, MakeHuman's CC0 assets, the Python venv, Surge XT, Instant Meshes, Audacity, Material Maker. A new machine
  or a new game starts with `ue-game-setup` (checks, a project template, compile, run and film commands).

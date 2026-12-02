# Making Unreal Engine games with these skills

When you start, plan, pitch or take over a game, or the user describes one, work in this order.

Before step 1, on a new machine or for a new game: `ue-game-setup`. Its `check_env.sh` must print `ENV_OK`, and a new
game starts from its `new_project.sh` (a C++ project that compiles, runs and films from the first build).

1. **Plan the assets and the look first.** Use `ue-game-asset-plan`. It:
   - reads what the game is (brief or pitch, reference board, project rules, user notes);
   - draws the look card and names the target look (`ue-lighting-and-cinematics`);
   - writes `Docs/asset_plan.md`: the profile, and every asset by role with its source and modification.
   Run its `check_asset_plan.py` until it prints `PLAN_OK`. If `Docs/asset_plan.md` exists, read it first and keep it
   current.
2. **Make the game log for its checks from the first build.** The game writes a director log (events and cuts), a
   per-frame camera and subject track, and a meta file beside each clip
   (`ue-visual-quality` `scripts/reference/FilmRecorder` writes them, and every frame; the `ue-game-setup` template
   has it wired in). Without them the clip checks cannot run (`ue-visual-quality`
   `scripts/checks/README.md`). When people or animals walk or act on camera, the game also writes `clip<N>_pose.csv`
   (feet or paws, pelvis, head, the drawn facing, each foot's ground height, sole height and planted flag:
   `ue-character-locomotion` `scripts/PoseLog.h`, wired into the setup template); `run_all.sh` then adds the motion
   check. When a hand holds something on camera, the game also dumps the pose of
   each kind of hold, with the held object where it is drawn, and `ue-tool-control-rig-grips` `contact_check.py` on it
   writes `clip<N>_grips.txt`; `run_all.sh` then prints its numbers (inform).
3. **Build the world so it is the same on every take.** For outdoor terrain or a lot of scattered dressing, build it
   from one plan, by code. The game's plan sets the content, and a new seed gives a new layout. Small sets (a room, one
   arena) can be placed by hand or by an editor script, but meet the same bar: every piece on the ground, the camera
   clear of everything. Order for a world built by code:
   - one plan file holds every number: seeds, counts, kinds, keep-outs, camera keys;
   - terrain by script, which also writes its height grid for ground queries (no traces at level start);
   - scatter by rule: Poisson spacing, keep-outs, slope limits per kind, seated on the lowest ground, clear of the
     camera path;
   - set pieces last (paths, bridges, buildings);
   - all of it built in C++ at level start, so every take shows the same world.

   The builder logs one line per problem and ends on a total (`problems=0` is the bar: `ue-visual-quality`, the gate).
   How, and the traps: `ue-game-tools` `references/pcg-notes.md`, with working code to adapt (not copy) in
   `scripts/reference/environment/`.
4. **Get the whole game playing first.** Before polishing any row, make one full run work end to end: menu, the loop,
   the ending and the result, with the assets the plan has ready and stand-ins (never shown to the user) only where a
   row is not built yet. Film that run and put it through the checks. Then upgrade row by row (step 5), filming again
   after each change.
5. **Build each row with the skill the plan names:**

   | Need | Skill |
   |---|---|
   | Where an asset comes from, its licence, fetch scripts | `ue-asset-sources` |
   | Making a fetched asset fit the game: surface, colour, wear, shape, style, size, budget, variants, people | `ue-asset-modifier` |
   | The quality bar and the build pipeline for characters, creatures, props, sets and kits | `ue-characters-and-assets` |
   | Surfaces | `ue-tool-material-maker` |
   | Grips, physics reactions, collision, remeshing, rigging, sound, profiling, filming | `ue-game-tools` and its `ue-tool-*` skills; write its Tools line first |
   | Hands that hold, pick up, carry, pour, eat with or pass something on camera (first-person hands too): Rigify weights on the character's own skeleton (a MetaHuman keeps its own skinning), then grips measured on that character; a starter kit's one-pose grip is a fail | `ue-tool-rigify`, then `ue-tool-control-rig-grips` |
   | People walking, running, pushing, climbing and acting: speed caps on the clips, foot lock, ground fit, root motion, custom modes | `ue-character-locomotion`, with `ue-character-movement` |
   | Four-legged animals: our own steering and gait, never the movement component's defaults | `ue-character-locomotion` `references/animals.md` |
   | Props with a mouth, ring, hole or hollow; hit reactions; rope bridges and loose bodies | `ue-tool-coacd`, `ue-tool-physics-control`, `ue-game-tools` `references/physics-notes.md` |
   | Level dressing and buildings by rule | `ue-procedural-generation`, `ue5-pcg-building` |
   | Light to the target look; Lumen with hardware ray tracing on RTX-class GPUs | `ue-lighting-and-cinematics` |
   | Shots: every cut answers a game event, leaves from and lands on the play camera | `ue-lighting-and-cinematics` (camera-motion-and-cuts.md §4c) |
6. **Review before showing anything** (`ue-visual-quality`):
   - Judge by eye against the target look first, in motion.
   - Then run the checks, from the game folder: `bash .claude/skills/ue-visual-quality/scripts/checks/run_all.sh . <clip
     number>`. Gates block a take; inform checks only print numbers (`ue-visual-quality` `references/review-loop.md` §10). A
     `CHECKS_NOT_RUN` line means the game does not write the logs those checks read: add them (step 2).
   - When a take fails by eye, fix the target before refilming.
   - End every take's report with a skills line: `Skills: loaded <names>; checks run <names>; numbers <the
     run_all rows, motion and grips results>; skipped <skill: why>`. Then "were the skills used?" has an answer.
7. **When the brief, board or style changes,** update the plan and the look card first, run the check again, then
   change the assets.

Follow every skill the plan names, all the way; each skill's own "Skip" rows still decide when it does not apply (a hand
a few dozen pixels tall needs no grip). A skill that is wrong for this game is fixed, or the fault is written in the
notes; it is never skipped or worked around. The project's own CLAUDE.md, the brief's rules and the user's choices
win over these skills.

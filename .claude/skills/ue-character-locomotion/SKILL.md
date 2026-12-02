---
name: ue-character-locomotion
description: >-
  How characters and animals move on screen in Unreal Engine 5, beyond the movement component: speed caps on each clip's
  own speed, foot lock, ground fit, heel-to-toe, springs on everything drawn, root motion sources for actions, custom
  movement modes for climbing and pushing, and four-legged animals in our own code (turn-limited steering, drawn yaw,
  reach windows, a stride clock, planted paws). Includes a per-frame motion check (foot slide, floating and sinking feet,
  shake, yaw snaps, sideways crab) and working reference code. Use it whenever a person or animal walks, runs, climbs,
  pushes, carries, swims or acts on camera, and whenever someone says feet slide or skate, the character jitters or
  shakes, floats, glides, strafes, stutters, "walks weirdly", or an animal moves like a toy.
---

# Character and animal locomotion

The movement component (`ue-character-movement`, the engine's `UCharacterMovementComponent`) moves the capsule. What
the camera sees is the drawn body, and that layer is ours: the upstream skill hands it to an animation skill that is not
shipped here. This skill is that layer, plus the rule for animals: write their locomotion yourself.

## Which tool for which need

| Need | Use | Do not |
|---|---|---|
| A human walking, running, jumping, on stairs and slopes | The movement component (`ue-character-movement`) plus the drawn-feet layer below | Trust the component alone for the feet |
| A human action that moves the body: kick, tackle, dive, mantle, knockback, arriving exactly on a spot | A root motion source on the movement component; `MaintainLastRootMotionVelocity` hands the clip's speed back to the walk | Write `Velocity` every frame with friction off (a dead stop when it ends) |
| Climbing, pushing, rolling, any special traversal | A custom movement mode: `PhysCustom` (call `Super::PhysCustom` first), `CalcVelocity`, `SafeMoveUpdatedComponent`, then keep the floor | Teleport the actor |
| **A four-legged animal** | **Our own code:** a body on the terrain's height grid, a turn-rate-limited heading, a procedural gait with world-planted paws ([references/animals.md](references/animals.md)) | The movement component plus Physics Control, then fixing faults one by one |
| A human reacting to hits, bumps, a heavy push | `ue-tool-physics-control` | Physics Control always on for an animal (hits only) |
| Motion clips | People: free mocap (Rocketbox, 100STYLE), or Meshy/Tripo humanoid clips when credits allow (`ue-asset-sources`) | Spend credits on animal motion without a one-animal trial: Meshy rigs and animates humanoids only; Tripo's quadruped rig is untested |

## Humans: the drawn-feet layer

Full detail and the shake causes: [references/humans.md](references/humans.md).

1. **Gaits on their measured speeds.** Measure each clip's ground speed. Set each pace's top speed to a clip's own speed.
   Blend only the two gaits that bracket the body's speed and play each near rate 1. This alone took foot slide from
   about 100 to 26 cm/s.
2. **Foot lock.** A planted foot holds its world position. It steps on a ~0.16 s arc when the clip's foot is ~22 cm
   away, or when holding it would stretch the leg past 99.5 % of its length and past the clip's own stretch + 3 %. The
   knee bends forward. Fade the lock out at a run.
3. **Ground fit.** Trace each foot onto the surface under it; lower the pelvis on a critically damped spring for the
   lower foot (cap ~18 cm, never past what the clip's own leg reaches); turn the foot to the surface. Run it before any
   hand IK (holds on camera: `ue-tool-control-rig-grips`). On a narrow board, stand the feet on the board's own plane.
4. **Heel to toe.** Hold the ankle from heel strike; from heel-off hold the ball of the foot and roll the ankle round it;
   release when the toe lifts.
5. **Continuous input.** No walk/run switch where the bot's or the player's usual pace sits.
6. **Springs on everything drawn:** pelvis height, facing (capped ~420°/s, turning on the spot as its own input), the
   speed the gaits read, gait weights (cross-faded over ≥0.22 s, lined up on each clip's left heel strike).
7. **One lift, not two.** Root motion and a clip must not both raise the body: take the capsule's rise out of a step-up clip.
8. **Custom modes count as grounded** for the feet: pushing, rolling and actions keep foot lock and ground fit.

## Animals: our own code

Full rules and code: [references/animals.md](references/animals.md).

- **Steering:** a quadruped cannot strafe. Travel may lead the facing by only a few degrees at speed; turn the heading at
  a capped rate (wolf-sized ~300°/s, small ~360°/s), wider when slow.
- **Drawn yaw:** carry it by the body's own turn and spring only the remainder (a spring alone trails a steady turn by
  2 × rate / ω).
- **Reach windows:** measure each leg's reach from its bones; size strides from it; shorten the stance as speed rises;
  keep stride rates under ~4 Hz on a 30 fps film (~4.5 Hz at 60).
- **Every step on the stride's clock;** never free-running catch-up steps. Put each landing inside the leg's reach.
- **Physical limit:** a paw stays down at most reach ÷ speed. Small animals at speed look frantic: slow them or scale them.
- **Maths:** never raise `Sin(PI * s)` to a fractional power without clamping the base (NaN legs).

## Log and check from the first run

Every moving character and animal writes one pose row per frame: frame, time, actor, the **drawn** yaw, the body
position, and the feet or paws, pelvis, head and chest in world space, with each foot's ground height and the foot
lock's planted flag. `scripts/PoseLog.h` writes exactly this beside each filmed clip (`clip<N>_pose.csv`, frame-aligned
with the film recorder), with each foot's height above its sole taken from the rest pose; the `ue-game-setup` template
has it wired in, so a game only adds its characters (`Pose.Add`). A log written by hand must give the sole height too
(`<foot>_sole`, or `--sole`): a foot BONE sits 10-17 cm above the sole and otherwise reads as floating on every planted
frame (the check prints a `MOTION_NOTE` when it suspects this). Then:

```bash
python scripts/motion_checks.py Saved/pose.csv            # one MOTION line per actor and a MOTION_RESULT line
python scripts/motion_checks.py --selftest                # proves every check fires on its fault
```

It reports planted-foot slide, floating and sinking planted feet, trunk shake (second difference in the body's own
frame, and zig-zag frames), yaw steps and sideways crab. It informs: read it with the clip. Prove each check on the old
behaviour behind a switch before trusting a zero, and find a fault by switching suspects off one at a time on a short
probe window (`ue-visual-quality` review-loop §5).

## Done when

- Planted feet slide under ~20 cm/s walking, ~12 cm/s pushing or rolling, ~1 cm/s standing or working in place (what
  the drawn-feet layer reached); no planted foot floats or sinks.
- No yaw step over 15° in a frame; animals: no frames sliding more than 30° off their facing at speed.
- Trunk shake has no zig-zag run: watch the pelvis and head in motion, full size, not in stills.
- Every action ends with the walk carrying on at the clip's speed, not a dead stop.

## Scripts and reference code

| Path | What it is |
|---|---|
| `scripts/motion_checks.py` | The per-frame motion check above (standard library only; `--selftest`) |
| `scripts/PoseLog.h` | Writes the pose log the check reads, for any rig (you name the bones); header-only, engine modules only |
| `scripts/reference/` | Working code from test builds, to read and adapt: root motion sources, a drawn-feet anim instance with foot lock, ground fit and full-body IK, custom movement modes (climb, push, roll), a quadruped movement component with the steering limit, a procedural quadruped gait and its anim instance, hit-only Physics Control for animals. Its README maps each file to a rule here |

Related: `ue-character-movement` (the movement component itself), `ue-tool-physics-control`, `ue-tool-coacd`,
`ue-characters-and-assets` (cast and clips), `ue-visual-quality` (`references/characters-and-motion.md`).

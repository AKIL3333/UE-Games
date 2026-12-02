# Four-legged animals: our own locomotion

Contents
1. Why not the movement component and Physics Control
2. Steering and the drawn yaw
3. Reach windows, strides and stance
4. The stride clock and ground contact
5. Maths traps and the physical limit
6. If you must use the movement component anyway
7. Physics Control on animals: hits only
8. What to log and check

## 1. Why not the movement component and Physics Control

On a wolf and her pups, each engine system caused a visible fault, and each was fixed only by writing around it:

| Fault | Cause | Fix |
|---|---|---|
| Floating 42-54 cm after a stalk | Crouch callbacks reset the mesh height from the class default | Override the crouch callbacks; re-seat the mesh every tick |
| Hanging 48 cm, unable to move | `InitCapsuleSize` after spawn (constructor only: the physics shape keeps the old size) | `SetCapsuleSize(R, H, true)`, then place the actor again |
| Sliding sideways, up to 178° off the facing | Friction steering swings the velocity faster than `RotationRate` turns the capsule; a drawn-yaw spring trails turns | A `CalcVelocity` lead limit; the drawn yaw carried by the capsule's own turn |
| Front shaking (869 zig-zag frames of 2700) | Physics Control: a simulated chest jointed to kinematic legs | Physics Control blended in only for hits |
| Legs drifting left and right, paws drawn 33 cm off | Kinematic bodies left at physics blend weight 1 | Blend weight 0 on legs and pelvis |
| Swimming like walking on water | Engine swimming needs a water volume | Our own paddle mode |
| A third to a half of steps off the beat | Free-running catch-up steps in the gait | Every step on the stride's clock |
| Paws inside a moving log | The ground test ignored the log as it settled | A paw that something settles over steps out |
| NaN forelegs for 215 frames | `Pow(Sin(PI * s), 0.7)` with a slightly negative base | Clamp the base; fall back to rest on NaN |

Deer with long legs at moderate speed read well from the first take on the plain gait engine. What would have been
simpler for the wolf and pups: **a kinematic body on the height grid** (no capsule physics), our own turn-limited
steering, and a procedural gait. That is the default for the next animal game.

## 2. Steering and the drawn yaw

- A quadruped cannot strafe: at speed the travel direction may lead the body's facing by only a few degrees. Turn the
  heading at a capped rate (wolf-sized ~300°/s, pup-sized ~360°/s), wider when slow, and slow down to turn back on itself.
- **Drawn yaw:** carry it by the body's own turn each frame (only turns a body can make in a step), and spring only the
  remainder. A spring alone trails a steady turn by 2 × rate / ω (60° behind on a fast turn). Cap the drawn yaw's change
  per frame.
- Code: `scripts/reference/animals/WPAnimal.cpp` (`StepPose`, the facing block) and `WPCharMove.cpp` (`CalcVelocity`).

```cpp
// the drawn facing carried by the body's turn; a snap stays with the spring
const float F0 = Facing, Cap = (bSmall ? 420.f : 380.f) * Dt;
const float Turn = DeltaDeg(PrevActorYaw, ActorYaw);
if (FMath::Abs(Turn) <= Cap) Facing += Turn;
SpringDeg(Facing, FacingV, ActorYaw, 10.f, Dt);
const float Dd = DeltaDeg(F0, Facing);
if (FMath::Abs(Dd) > Cap) { Facing = F0 + FMath::Sign(Dd) * Cap; FacingV = FMath::Clamp(FacingV, -Cap / Dt, Cap / Dt); }
PrevActorYaw = ActorYaw;
```

## 3. Reach windows, strides and stance

- Measure each leg's reach from its bones: the two bones above the paw at 0.97 of their length, the body's running drop,
  and the shoulder blade's swing for forelegs. Windows along the body measured on stock scans:

  | Animal | Fore | Hind |
  |---|---|---|
  | Wolf-sized dog | −20 to +42 cm | −23 to +50 cm |
  | Pup | −9 to +18 cm | −10 to +21 cm |
  | Roe deer | −23 to +53 cm | −25 to +51 cm |

- Size strides from the windows. A stance must not outrun its leg: as speed rises, shorten the duty (time on the ground),
  as real gallops do (a trot around 0.40).
- Stride rates under ~4 Hz on a 30 fps film (pups ~3.8, wolf ~2.7, deer ~3.0 worked).
- Speeds that worked (cm/s, walk / trot / lope / sprint): wolf 150 / 380 / 650 / 1060; pups 95 / 230 / 380 / 470;
  deer 125 / 330 / 620 / 900.

## 4. The stride clock and ground contact

- Every step on the stride's clock:
  - a landing that falls between two frames is put down where it lands;
  - a paw out of reach late in its stance lifts early and swings to its next footfall;
  - never free-running catch-up steps.
- Put each landing down inside the leg's reach.
- Plant paws in the world on the drawn ground (the height grid; a settling log's surface). A planted paw that something
  comes down over steps out.
- Code: `WPAnimal.cpp` (`StepGait`), `WPQuadAnim.h/.cpp` (the code-only anim instance: body turned about its middle,
  pose layers, each leg solved onto its paw's world target, paw laid on the ground's normal).

## 5. Maths traps and the physical limit

- Never take a fractional power of `Sin(PI * s)`: it goes slightly negative near the ends and gives NaN. Clamp the base,
  and fall back to the rest pose if a solve meets a NaN.
- A paw stays down at most reach ÷ speed. 24 cm pups at 4.7 m/s get ~1.6 frames at 30 fps: small animals at speed look
  frantic. Slow them, or make them bigger.

## 6. If you must use the movement component anyway

- **Crouch:** override `OnStartCrouch` / `OnEndCrouch`; re-seat the mesh and `BaseTranslationOffset` every tick.
- **Resizing after spawn:** `SetCapsuleSize(R, H, true)`, never `InitCapsuleSize`; place the actor again.
- **Strafing:** override `CalcVelocity` so the acceleration leads the facing by ≤12° at a run and ≤70° standing. Save and
  restore `AnalogInputModifier` round the call: every sub-step reads it.

```cpp
void UQuadMove::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
    const float KeepAnalog = AnalogInputModifier;          // read by every sub-step: changed for this call only
    if (MovementMode == MOVE_Walking && !bFluid && UpdatedComponent)
    {
        const FVector Fwd = UpdatedComponent->GetForwardVector().GetSafeNormal2D();
        const FVector A2(Acceleration.X, Acceleration.Y, 0.f); const float Amag = A2.Size();
        if (Amag > KINDA_SMALL_NUMBER && !Fwd.IsNearlyZero())
        {
            const FVector Want = A2 / Amag;
            const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Fwd, Want), -1.f, 1.f)));
            const float Lead = FMath::Lerp(70.f, 12.f, FMath::Clamp(Velocity.Size2D() / 300.f, 0.f, 1.f));
            if (Ang > Lead)
            {
                const float Sgn = FVector::CrossProduct(Fwd, Want).Z >= 0.f ? 1.f : -1.f;
                Acceleration = Fwd.RotateAngleAxis(Lead * Sgn, FVector::UpVector) * Amag;   // the capsule turns toward this too
                AnalogInputModifier = KeepAnalog * FMath::Lerp(1.f, 0.5f, FMath::Clamp((Ang - 70.f) / 110.f, 0.f, 1.f));
            }
        }
    }
    Super::CalcVelocity(DeltaTime, Friction, bFluid, BrakingDeceleration);
    AnalogInputModifier = KeepAnalog;
}
```

- **Swimming:** the engine's needs a water volume (a placed one brings in engine content): write a paddle mode with the
  back at the water line.
- Custom modes that worked on animals: push (shoulder to a log, force-driven), tug (jaws on a stick held by a Physics
  Control control), hold (braced in place), beam (walking a log), paddle. Code: `WPCharMove.h/.cpp`.

## 7. Physics Control on animals: hits only

On many quadruped rigs the shoulders and forelegs hang from the neck. A simulated chest and neck jointed to kinematic legs
shake the front. Blend the simulation in only for a hit: 0.07 s in, held to 0.55 s, 0.45 s out. Set the legs' and
pelvis's physics blend weight to 0. Switch off contacts between the bodies Physics Control drives (knocks arrive as
impulses). The tail: parent-space only, a little softer than the spine. A body brought down goes to a full ragdoll.
Code: `WPPhys.cpp`; the hit-only blend is also in `ue-tool-physics-control` `scripts/physctl_setup.cpp`.

## 8. What to log and check

Log every animal per frame: each paw, pelvis, head, chest, the drawn facing, and each paw's planted flag and ground
height. `scripts/motion_checks.py` counts floating, sinking and sliding planted paws, trunk shake, yaw steps and sideways
crab (`crab`, the body sliding off its facing). Also count in the game: off-beat steps (a leg stepping outside the
stride clock) and NaN frames. Measured on a wolf as these fixes went in: floating paws 589 → 27, planted-paw slides
121 → 7, body jolts 66 → 5, yaw steps 22 → 0, NaN frames 215 → 0; then the steering limit and the stride clock cut frames
sliding more than 30° off the facing from 38 to 4, and running frames with an off-beat leg from 41 % to 7 %.

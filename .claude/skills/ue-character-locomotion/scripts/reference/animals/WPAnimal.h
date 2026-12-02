#pragma once
// Every animal in the valley: the she-wolf, her three pups and the deer. Each is an ACharacter moved by the engine's CharacterMovementComponent
// with the game's custom modes (UWPCharMove: ue-character-movement), drawn by a code-only anim instance (UWPQuadAnim) from a gait engine that
// runs here on the game thread after the movement: per-foot world plants (a paw that is down never slides), swings on arcs to predicted
// landings, footfall timings per gait (walk, trot, gallop) blended by speed, the body's bob, pitch and roll from where its feet stand.
// The spine, neck, head and tail are simulated and pulled back to that animation by Physics Control (WPPhys.cpp: ue-tool-physics-control),
// so pounces, splashes, the log and the tug land on the body.
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Templates/PimplPtr.h"
#include "WPAnimal.generated.h"

class UWPQuadAnim; class UWPCharMove; class AWPGameMode;

UENUM() enum class EWPKind : uint8 { Wolf, Pup, Deer, Stag };

/** what a body is doing; the pose layers follow it (eased) */
UENUM() enum class EWPAct : uint8 { Move, Stalk, Sit, Howl, Bow, Push, Tug, Swim, Air, Pounce, Graze, Alert, Lie, Fall, Shake, Scramble, Wrestle, Bite };

/** the input a player, the bot or an animal's own mind writes each step */
USTRUCT() struct FWPInput
{
	GENERATED_BODY()
	FVector2D Move = FVector2D::ZeroVector;      // world xy, length 0..1 (1 = this gait's top speed)
	bool bSprint = false, bCrouch = false, bJump = false;
	bool bUse = false;                           // pressed this step: push the log, take the stick, call
	bool bUseHeld = false;
	bool bPounce = false, bHowl = false;
	/** an aim for a leap or a pounce (world cm), set with bJump / bPounce */
	FVector Aim = FVector::ZeroVector;
	/** the speed a leap lands with along its way (cm/s): a bound on open ground runs on, a leap onto a stone stops on it */
	float Carry = 140.f;
};

/** one leg of the gait engine (world cm) */
struct FWPFoot
{
	FVector Plant = FVector::ZeroVector;         // where the paw stands (on the ground under it), while planted
	FVector From = FVector::ZeroVector;          // where the swing left
	FVector To = FVector::ZeroVector;            // the predicted landing
	FVector Drawn = FVector::ZeroVector;         // where the paw is drawn this step
	FVector Normal = FVector::UpVector;          // the ground's normal under it
	bool bPlanted = true; float Swing = 0.f, SwingLen = 0.25f, Lift = 0.f;
	float PrevPhase = 0.f, Roll = 0.f;           // roll: the paw up on its toes (deg) at push-off
	float Fold = 0.f;                            // the metapodial's tilt (deg): + paw forward of the joint above, - back (push-off, the swing's fold)
	bool bStepping = false;                      // an idle settling step
	bool bEarly = false; float RelP = 0.f;       // lifted early (out of reach) at stride phase RelP: it swings until this leg's next footfall
	float LastP = 0.f, SwingStep = 0.f;          // last step's stride phase for this leg; how far the swinging paw moved last step (cm)
	uint8 Why = 0;                               // why the last catch-up step began (the log): 1 past its reach window, 2 far behind, 3 far off, 4 the pose missed it, 5 a swing cut short
};

struct FWPGaitImpl;

UCLASS()
class MYGAME_API AWPAnimal : public ACharacter
{
	GENERATED_BODY()
public:
	AWPAnimal(const FObjectInitializer& OI);
	virtual ~AWPAnimal() override;
	/** build: mesh, materials, capsule, movement tuning and Physics Control for this kind */
	virtual void Setup(EWPKind InKind, AWPGameMode* InGame, int32 InIndex);
	/** one fixed step: the mind (subclass), the movement input, then (after the CMC has moved) the gait and the pose */
	virtual void Think(float Dt) {}
	void ApplyInput(float Dt);
	void StepGait(float Dt);
	void StepPose(float Dt);
	void StepPhysics(float Dt);
	UWPCharMove* Move() const;
	FVector BoneW(const FName& Bone) const;
	FVector HeadW() const;
	FVector Feet() const;                         // the ground point under the body (cm)
	/** a blow, a pounce, a splash or a bump: the simulated spine, neck, head and tail take it (queued until they simulate) */
	void Knock(const FVector& Impulse, const FName& Bone = NAME_None);
	/** let the whole body go (a deer brought down): every body simulates and falls; the movement stops */
	void Ragdoll(const FVector& Impulse);
	FString ResultLine() const;

	UPROPERTY() TObjectPtr<UWPQuadAnim> Anim;
	UPROPERTY() TObjectPtr<AWPGameMode> Game;
	UPROPERTY() TArray<TObjectPtr<UActorComponent>> BuildExtras;
	EWPKind Kind = EWPKind::Wolf; int32 Index = 0;
	FWPInput In;
	EWPAct Act = EWPAct::Move; float ActT = 0.f;
	void SetAct(EWPAct A) { if (Act != A) { Act = A; ActT = 0.f; } }

	// ---- body measures (from the skeleton, cm): leg lengths, hip and shoulder heights, body length; the speeds of this body
	float LegH = 70.f, BodyLen = 120.f, HipX = -40.f, ShoulderX = 40.f, HalfW = 10.f;
	float WalkV = 150.f, TrotV = 380.f, LopeV = 650.f, SprintV = 1050.f, CrouchV = 120.f;

	// ---- the gait engine (game thread; read by the anim)
	FWPFoot Foot[4];                              // 0 LF, 1 RF, 2 LH, 3 RH
	float Phase = 0.f, Freq = 1.f, Duty = 0.62f, Offs[4] = { 0.25f, 0.75f, 0.f, 0.5f };
	float GaitW[3] = { 1.f, 0.f, 0.f };           // walk, trot, gallop (eased)
	float Speed = 0.f, YawRate = 0.f, Accel = 0.f, SmoothSpeed = 0.f;
	FVector BodyOffset = FVector::ZeroVector;     // component space (cm): bob and settle
	float BodyPitch = 0.f, BodyRoll = 0.f, SpinePitch = 0.f, SpineYaw = 0.f, LeanRoll = 0.f;
	/** the drawn yaw (deg): a critically damped spring toward the capsule's yaw. A leap, the push, the tug and the movement component's
	 *  fixed turn rate set the capsule's rotation in one step (measured: 17-107 deg in a frame); the body turns over a few frames instead,
	 *  and the gait plants its paws round the drawn body */
	float Facing = 0.f, FacingV = 0.f;
	/** the body's momentum (world cm): what the capsule's velocity changes beyond a body's real acceleration (a leap stopping dead on a
	 *  stone, a collision correction, a start) is carried by the drawn body and eased back over the planted paws (measured: 15-22 cm jolts) */
	FVector MomOff = FVector::ZeroVector, MomOffV = FVector::ZeroVector;
	/** the crouch before a leap (0..1, the body dips on its legs), and how far the body is lowered so its lowest paw reaches its ground (cm) */
	float GatherW = 0.f, LowerFor = 0.f;
	float GroundPitch = 0.f, GroundRoll = 0.f;

	// ---- pose layers the anim blends (0..1, eased) and their parameters
	float StalkW = 0, SitW = 0, HowlW = 0, BowW = 0, PushW = 0, TugW = 0, SwimW = 0, AirW = 0, PounceW = 0, GrazeW = 0, AlertW = 0, LieW = 0, ShakeW = 0, WrestleW = 0;
	FVector LookAt = FVector::ZeroVector; float LookW = 0.f;
	float Jaw = 0.f, EarsBack = 0.f, EarsUp = 0.f, TailUp = 0.f, TailWag = 0.f, TailWagT = 0.f, Breath = 0.f, Pant = 0.f;
	FVector AirVel = FVector::ZeroVector;         // the leap's velocity (the air pose reads its pitch)
	float SwimPhase = 0.f, ShakeT = 0.f, WrestleT = 0.f;
	bool bGrounded = true, bInWater = false; float AirT = 0.f, LandT = 9.f, LandSpeed = 0.f, WaterZ = -1e6f;
	bool bRagdoll = false;

	// ---- tallies for the result line and the checks
	float SlipWorst = 0.f; int32 Steps = 0, Knocks = 0;
	/** the drawn result, measured each frame after the pose (autoplay: CheckDrawn): a planted paw above or into the ground under it, a
	 *  planted paw sliding, the pelvis jolting (its second difference), the drawn yaw stepping */
	struct FDrawnCheck { float FloatWorst = 0, SinkWorst = 0, SlideWorst = 0, JoltWorst = 0, YawStepWorst = 0, CrabWorst = 0; int32 FloatN = 0, SinkN = 0, SlideN = 0, JoltN = 0, YawN = 0, CrabN = 0, OffBeatN = 0, RunN = 0; };
	FDrawnCheck Drawn;
	float PawGap[4] = { 0, 0, 0, 0 }, PawSlide[4] = { 0, 0, 0, 0 }, PelvisJolt = 0.f, YawStep = 0.f;
	FVector PrevPelvis = FVector::ZeroVector, PrevPelvis2 = FVector::ZeroVector, PrevSolved[4]; bool PrevPlanted[4] = { false, false, false, false };
	float PrevFacing = 0.f; int32 DrawnFrames = 0, SinceTeleport = 0;
	void CheckDrawn(float Dt);
	TPimplPtr<FWPGaitImpl> Impl;
	/** after its movement component has moved it (tick prerequisite): the gait, the pose and Physics Control, before the mesh evaluates */
	virtual void Tick(float Dt) override;
	/** ACharacter's crouch sets the mesh's height from the class default (0) plus the adjustment: the mesh is placed by Setup at the
	 *  capsule's foot, so a crouch lifted the body 54 cm and the stand after it left it 42 cm up for the rest of the run (an earlier take's hunt and
	 *  ending). The mesh is set back on the capsule's foot after each */
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	/** the mesh on the capsule's foot, turned to the drawn yaw */
	void SeatMesh();
protected:
	virtual void BeginPlay() override;
	void MeasureSkeleton();
	void SetupPhysicsControl();                   // WPPhys.cpp
	FVector RestFootC(int32 Leg) const;
	/** a paw planted: its footfall for the soundtrack */
	void PawSound(int32 Leg, const FVector& At, float Level);           // the foot's rest spot in the actor frame (cm, x forward, y right)
};

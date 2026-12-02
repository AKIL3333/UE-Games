#pragma once
// The scavenger's code-only anim instance (forked from the climbing build). Layers: locomotion blended by speed from the Rocketbox gaits
// (idle, slow walk, walk, brisk walk, run, sprint; phase-synced, each at the rate that matches the body's speed), the push and the low push
// for a rolled drum (the whole body driving), the carry and the plank carry and the balance (upper-body overlays on the gait), the one-shots
// on the action's clock (lift, set down, plank lift and lay, lever, step up, the cheer), the air poses and a landing dip.
// Then the correctors (the movement pass): every planted foot is locked where it landed in the world and steps on an arc when
// the body leaves it behind (an earlier game's SolveLock), each foot is fitted onto the ground traced under it (the plank's slope,
// crate tops, the dock) with the pelvis lowered for the lower foot and the foot turned to the surface; then the hands onto their targets
// (the Full Body IK solve, PBIK), then the head turns to what he is about to work on.
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "BonePose.h"
#include "WYAnim.generated.h"

class UAnimSequence; class AWYHero;

/** the hands' and feet's goals for one pose (component space cm) and their weights, for a build's whole-body solve */
struct FWYLimbGoals { FVector Hand[2], Foot[2]; float HandW[2] = { 0, 0 }, FootW[2] = { 0, 0 }; bool bClimb = false; };
struct FWYBodySolver;
/** per build (WYMove.cpp): solve the whole body onto the limb goals (with Full Body IK: the PBIK solver, so the spine and the
 *  clavicles share each reach; without it: nothing, our two-bone reaches do it). Returns true when it placed the limbs itself. */
bool WYWholeBodySolve(FWYBodySolver*& State, FCSPose<FCompactPose>& CS, const FWYLimbGoals& Goals);
void WYWholeBodyFree(FWYBodySolver* State);

UCLASS(Transient, NotBlueprintable)
class MYGAME_API UWYAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	UWYAnim();
	static UAnimSequence* Clip(const FString& Name);
	/** the hero's state -> layer weights and clocks (once per engine frame) */
	void Feed(const AWYHero* H, float Dt);

	static constexpr int32 NG = 5;
	/** the gaits, slowest first: slow walk, walk, brisk walk, run, sprint (their measured ground speeds, cm/s) */
	struct FGait { UAnimSequence* Seq = nullptr; float Speed = 100.f; float Len = 1.f; float Offset = 0.f; };
	FGait Gaits[NG];
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Idle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> JumpUp;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Fall;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Land;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Push;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PushLow;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Carry;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PlankCarry;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Balance;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Stagger;
	/** the one-shot playing now (Lift, Place, PlankLift, PlankPlace, Lever, StepUp, Cheer) on the action's clock */
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Shot;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAnimSequence>> Shots;
	/** every clip the proxy reads, held by a reflected property (a plain struct's pointer is not seen by the collector: it crashed after a minute) */
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Keep;

	// layer state (read by the proxy)
	float IdleT = 0.f, IdleW = 1.f, Phase = 0.f, GaitW[NG] = { 0, 0, 0, 0, 0 }, GaitT[NG] = { 0, 0, 0, 0, 0 };
	float AirW = 0.f, AirT = 0.f, FallW = 0.f, LandW = 0.f, LandT = 0.f;
	float PushW = 0.f, PushT = 0.f, RollW = 0.f, CarryW = 0.f, PlankW = 0.f, ShotW = 0.f, ShotT = 0.f, StaggerW = 0.f, StaggerT = 0.f, BalanceW = 0.f;
	float LeanFwd = 0.f, LeanSide = 0.f, LeanFwdV = 0.f, LeanSideV = 0.f;
	// IK targets (world cm) and weights
	FVector HandT[2], FootT[2]; float HandW[2] = { 0, 0 }, FootW[2] = { 0, 0 };
	/** the elbow bend directions (world) for the IK */
	FVector ElbowDir[2], KneeDir[2];
	float LogRate = 0.f;
	/** his speed as the gait reads it (eased) */
	float GaitS = 0.f, GaitSV = 0.f;
	FVector PrevV = FVector::ZeroVector;

	// ---- the feet (the correctors): lock and ground fit
	/** how much the feet are locked and fitted (eased; 0 in the air and on the root-motion step up) */
	float FootFitW = 0.f;
	/** how much a planted foot is held in the world (1 walking; fades out at a run, 2-3 m/s) */
	float FootLockW = 1.f;
	/** the mesh component's world transform last frame and this frame (a locked foot is carried through the change, so it stays put in the world) */
	FTransform PrevCT = FTransform::Identity, NowCT = FTransform::Identity; bool bHaveCT = false, bFeetReset = true;
	/** the ground under each foot: height above the component's origin (cm) and its normal, in component space (eased), and whether a trace found it */
	float GroundZ[2] = { 0, 0 }, GroundZV[2] = { 0, 0 }; FVector GroundN[2] = { FVector::UpVector, FVector::UpVector }; bool bGround[2] = { false, false };
	/** on the step up: how far the root motion has lifted the capsule, weighted by the clip's weight (the clip lifts the pelvis as much itself) */
	float StepDzW = 0.f;
	/** each foot's ground as traced this frame (world), for the check */
	float GroundWorldZ[2] = { 0, 0 };
	// ---- the head: turned to a world point (yaw and pitch in his own frame, eased) and how much
	float LookYaw = 0.f, LookPitch = 0.f, LookYawV = 0.f, LookPitchV = 0.f, LookW = 0.f;
	// ---- what the proxy last did (read back for the checks and the log)
	bool FootPlanted[2] = { false, false }; FVector FootDrawnCS[2] = { FVector::ZeroVector, FVector::ZeroVector }; float PelvisDrop = 0.f; int32 FootSteps = 0, FootStepsReach = 0;
	float DbgDist[2] = { 0, 0 }, DbgNeed[2] = { 0, 0 }, DbgClipNeed[2] = { 0, 0 }; bool DbgToe[2] = { false, false };
	/** the clip-time rate of each push cycle per cm pushed (1 / the clip's travel per second of clip time) */
	float PushPerCm = 1.f / 70.f, RollPerCm = 1.f / 62.f;
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void NativeInitializeAnimation() override;
	uint64 LastFrame = 0;
};

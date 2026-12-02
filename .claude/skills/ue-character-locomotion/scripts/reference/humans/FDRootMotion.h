#pragma once
// (ue-character-movement, "Root Motion" and "Common Mistakes"): a footballer's authored action (a kick, a tackle, a dive, a fall)
// moves the capsule along its clip's root track through a root motion source on the character movement component, instead of writing
// the movement component's Velocity every frame with friction and braking switched off. The source samples the clip's root track over
// each movement tick (Override mode): the CMC skips CalcVelocity while it runs, and its finish-velocity rule hands the last root velocity
// back to normal walking (friction and braking then slow it as they do any other velocity).
#include "CoreMinimal.h"
#include "GameFramework/RootMotionSource.h"
#include "FDRootMotion.generated.h"

class UAnimSequence;

USTRUCT()
struct FRootMotionSource_FDClip : public FRootMotionSource
{
	GENERATED_USTRUCT_BODY()

	FRootMotionSource_FDClip();
	virtual ~FRootMotionSource_FDClip() = default;

	/** the action's clip; its root track (component space, +X forward) is the motion */
	UPROPERTY() TObjectPtr<UAnimSequence> Clip = nullptr;
	/** clip seconds per second (the anim instance plays the clip at the same rate) */
	UPROPERTY() float Rate = 1.f;
	/** the actor's yaw when the action began (degrees): the clip's +X points along it for the whole action */
	UPROPERTY() float Yaw = 0.f;
	/** a looping clip (the full-time cheer) wraps its root track */
	UPROPERTY() bool bLoop = false;
	/** the clip time reached (a showcase warps the kick's clock: the source follows the anim's own rate, not a fixed one) */
	UPROPERTY() float ClipT = 0.f;

	virtual FRootMotionSource* Clone() const override;
	virtual bool Matches(const FRootMotionSource* Other) const override;
	virtual bool MatchesAndHasSameState(const FRootMotionSource* Other) const override;
	virtual bool UpdateStateFrom(const FRootMotionSource* SourceToTakeStateFrom, bool bMarkForSimulatedCatchup = false) override;
	virtual void PrepareRootMotion(float SimulationTime, float MovementTickTime, const ACharacter& Character, const UCharacterMovementComponent& MoveComponent) override;
	virtual bool NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess) override;
	virtual UScriptStruct* GetScriptStruct() const override;
	virtual FString ToSimpleString() const override;
	virtual void AddReferencedObjects(class FReferenceCollector& Collector) override;

	/** the clip's root position over the ground (cm, clip frame) at clip time T */
	static FVector2D RootAt(const UAnimSequence* S, float T);
	/** the root travel between clip times T0 and T1 (wrapping a looping clip) */
	static FVector2D RootTravel(const UAnimSequence* S, float T0, float T1, bool bLoop);
};

template<>
struct TStructOpsTypeTraits<FRootMotionSource_FDClip> : public TStructOpsTypeTraitsBase2<FRootMotionSource_FDClip>
{
	enum { WithNetSerializer = true, WithCopy = true };
};

/** a showcase (ue-character-movement, Root Motion): the last metres of a run-up onto a planned stand point. A straight path whose speed
 *  eases from the speed the runner brings (V0) to the arrival speed (V1) on a cubic Hermite, in Override mode, so the capsule lands on the
 *  point when the source ends (Duration) and the kick clip can start exactly where the planner put it. */
USTRUCT()
struct FRootMotionSource_FDGlide : public FRootMotionSource
{
	GENERATED_USTRUCT_BODY()

	FRootMotionSource_FDGlide();
	virtual ~FRootMotionSource_FDGlide() = default;

	UPROPERTY() FVector From = FVector::ZeroVector;
	UPROPERTY() FVector To = FVector::ZeroVector;
	/** speeds along the path at the start and the end (cm/s) */
	UPROPERTY() float V0 = 0.f;
	UPROPERTY() float V1 = 0.f;

	/** where the capsule should be (over the ground) at source time T */
	FVector At(float T) const;
	virtual FRootMotionSource* Clone() const override;
	virtual bool Matches(const FRootMotionSource* Other) const override;
	virtual bool MatchesAndHasSameState(const FRootMotionSource* Other) const override;
	virtual bool UpdateStateFrom(const FRootMotionSource* SourceToTakeStateFrom, bool bMarkForSimulatedCatchup = false) override;
	virtual void PrepareRootMotion(float SimulationTime, float MovementTickTime, const ACharacter& Character, const UCharacterMovementComponent& MoveComponent) override;
	virtual bool NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess) override;
	virtual UScriptStruct* GetScriptStruct() const override;
	virtual FString ToSimpleString() const override;
};

template<>
struct TStructOpsTypeTraits<FRootMotionSource_FDGlide> : public TStructOpsTypeTraitsBase2<FRootMotionSource_FDGlide>
{
	enum { WithNetSerializer = true, WithCopy = true };
};

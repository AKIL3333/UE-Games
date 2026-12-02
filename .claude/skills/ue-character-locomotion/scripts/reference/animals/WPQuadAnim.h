#pragma once
// The animals' code-only anim instance: no clips. AWPAnimal's gait engine (game thread) feeds it each frame; its proxy builds the pose of the
// Rocketbox quadruped rig (Pelvis, Spine..Spine2, Neck..Neck2, Head, Xtra_Mouth, Ear_L/R, L/R_Clavicle-UpperArm-Forearm-Hand-Finger0,
// L/R_Thigh-Calf-Foot-Toe0, Tail..Tail3) in component space: the body turned about its middle (pitch, roll, lean), the pose layers (stalk,
// sit, howl, play bow, push, tug, leap, swim, rear-up), the spine bent, the neck and head turned to what she looks at, jaw, ears and tail; then
// each leg solved onto its paw's world target: the metapodial (metatarsus / metacarpus) set by its fold angle, a two-bone solve above it
// (the stifle bending forward, the elbow back), the paw laid on the ground's normal. Component space here: +X the animal's left, +Y forward,
// +Z up (the glTF import of Blender's -Y-forward rig).
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "WPQuadAnim.generated.h"

/** what the gait engine gives the pose each frame (world cm where it says so) */
struct FWPQuadIn
{
	FVector FootW[4] = { FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector };   // ground contact (world): LF RF LH RH
	FVector FootN[4] = { FVector::UpVector, FVector::UpVector, FVector::UpVector, FVector::UpVector };
	float Fold[4] = { 0, 0, 0, 0 };              // the metapodial's tilt (deg): + paw forward of the joint above it (a sit), - back (push-off, the swing's fold)
	float ToeRoll[4] = { 0, 0, 0, 0 };           // the paw up on its toes (deg)
	float Reach = 1.f;                           // 1: the paws are where the gait puts them; 0: the rest pose's legs (a ragdoll)
	FVector BodyOff = FVector::ZeroVector;       // component space (cm)
	float Pitch = 0, Roll = 0, SpinePitch = 0, SpineYaw = 0, NeckPitch = 0, HeadPitch = 0;
	FVector LookW = FVector::ZeroVector; float LookWt = 0;
	float Jaw = 0, EarsBack = 0, EarsUp = 0, TailUp = 0, TailWag = 0, TailWagT = 0, TailSide = 0, Breath = 0;
	float SitW = 0, BowW = 0, HowlW = 0, StalkW = 0, PushW = 0, TugW = 0, SwimW = 0, AirW = 0, RearW = 0, GrazeW = 0;
	float AirPitch = 0;
	float NeckUpBase = 0;                        // the deer's neck carried up from its grazing rest pose (deg)
	float LegH = 70.f;
	FTransform Comp = FTransform::Identity;
};

UCLASS(Transient, NotBlueprintable)
class MYGAME_API UWPQuadAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	FWPQuadIn In;
	/** the paws' drawn positions after the solve (world cm), for the checks (a planted paw must not slide) */
	FVector SolvedPaw[4];
	float ReachMiss[4] = { 0, 0, 0, 0 };          // how far each paw fell short of its target (cm)
	int32 PoseNaNs = 0;                           // legs left at rest because their solve met a NaN (a check: must stay 0)
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void NativePostEvaluateAnimation() override;
};

#pragma once
// The technicians' anim instance, native and graph-free (no AnimBP).
//  - clip changes crossfade over BlendSecs (single-node PlayAnimation snapped the pose: a blend pop at every switch);
//  - turning to watch the drone is an upper-body twist (spine -> head), so the feet stay planted (rotating the whole
//    component slid both feet around the root: a foot slide).
// Each clip is a tick record, so Animation Insights traces its blend weight and time (read headless by UCRTraceRead).
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "CRTechAnim.generated.h"

class UAnimSequence;

USTRUCT()
struct FCRTechProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()
	FCRTechProxy() {}
	FCRTechProxy(UAnimInstance* I) : FAnimInstanceProxy(I) {}
	virtual void PreUpdate(UAnimInstance* I, float Dt) override;
	virtual void UpdateAnimationNode(const FAnimationUpdateContext& Ctx) override;
	virtual bool Evaluate(FPoseContext& Out) override;

	UAnimSequence* Clip[2] = { nullptr, nullptr };   // 0 current, 1 the one fading out (kept alive by UCRTechAnim::Keep)
	float Time[2] = { 0.f, 0.f }; bool bLoop[2] = { true, true }; FMarkerTickRecord Marker[2]; FDeltaTimeRecord Dtr[2];
	float Blend = 1.f, Twist = 0.f;
	TArray<int32> TwistBones; TArray<float> TwistW;
	static constexpr float BlendSecs = .35f;
};

UCLASS(Transient, NotBlueprintable)
class GAMECORE_API UCRTechAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Want;
	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Keep;
	bool bWantLoop = true;
	float Twist = 0.f;                                 // upper-body yaw in degrees, component space (+ = toward +Y)
	TArray<int32> TwistBones; TArray<float> TwistW;    // mesh bone indices pelvis-up, weights summing to 1
	void Play(UAnimSequence* S, bool bLoop) { if (S) { Want = S; bWantLoop = bLoop; Keep.AddUnique(S); } }
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FCRTechProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* P) override { delete P; }
};

// Reads an Animation Insights trace and a Chaos VD recording headless, from the editor's own analysis
// (TraceServices + GameplayInsights' AnimationProvider, ChaosVD's trace provider). Run from a pythonscript commandlet:
//   unreal.CRTraceRead.read_anim('/abs/run.utrace', '/abs/anim.csv')   pose (world bone positions) + tick records (clip, weight)
//   unreal.CRTraceRead.read_cvd('/abs/rec.utrace', '/abs/cvd.csv')     every non-static particle per solver frame and stage
UCLASS()
class GAMECORE_API UCRTraceRead : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category = "CR") static FString ReadAnim(const FString& Trace, const FString& OutCsv);
	UFUNCTION(BlueprintCallable, Category = "CR") static FString ReadCvd(const FString& Trace, const FString& OutCsv);
};

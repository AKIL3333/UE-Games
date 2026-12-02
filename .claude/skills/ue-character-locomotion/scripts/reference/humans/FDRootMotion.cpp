#include "FDRootMotion.h"
#include "Animation/AnimSequence.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UObject/CoreNet.h"
#include "FDPlayer.h"
#include "FDAnim.h"

FRootMotionSource_FDClip::FRootMotionSource_FDClip()
{
	AccumulateMode = ERootMotionAccumulateMode::Override;
	// what the walk inherits when the action ends: the clip's last root velocity, then the CMC's own friction and braking
	FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::MaintainLastRootMotionVelocity;
}

FVector2D FRootMotionSource_FDClip::RootAt(const UAnimSequence* S, float T)
{
	if (!S) return FVector2D::ZeroVector;
	const FTransform R = S->ExtractRootTrackTransform(FAnimExtractContext(static_cast<double>(T)), nullptr);
	return FVector2D(R.GetLocation().X, R.GetLocation().Y);
}

FVector2D FRootMotionSource_FDClip::RootTravel(const UAnimSequence* S, float T0, float T1, bool bLoop)
{
	if (!S) return FVector2D::ZeroVector;
	const float L = S->GetPlayLength();
	if (!bLoop || L <= UE_SMALL_NUMBER) return RootAt(S, FMath::Clamp(T1, 0.f, L)) - RootAt(S, FMath::Clamp(T0, 0.f, L));
	// a looping clip: the pieces either side of each wrap, summed
	FVector2D D = FVector2D::ZeroVector; float t = FMath::Fmod(FMath::Max(T0, 0.f), L), Left = FMath::Max(0.f, T1 - T0);
	while (Left > UE_SMALL_NUMBER)
	{
		const float Step = FMath::Min(Left, L - t);
		D += RootAt(S, t + Step) - RootAt(S, t);
		Left -= Step; t += Step;
		if (t >= L - UE_SMALL_NUMBER) t = 0.f;
	}
	return D;
}

void FRootMotionSource_FDClip::PrepareRootMotion(float SimulationTime, float MovementTickTime, const ACharacter& Character, const UCharacterMovementComponent& MoveComponent)
{
	RootMotionParams.Clear();
	if (Clip && MovementTickTime > UE_SMALL_NUMBER)
	{
		// the clip's travel over this movement tick, turned into the world by the action's yaw, as the velocity that covers it; on the anim's
		// own clock when it plays this clip (a showcase speeds the kick's downswing up), else at the fixed rate
		float R = Rate;
		if (const AFDPlayer* P = Cast<const AFDPlayer>(&Character)) if (P->Anim && P->Anim->Action == Clip) R = P->Anim->ActionRate;
		const float T0 = ClipT, T1 = ClipT + SimulationTime * R; ClipT = T1;
		const FVector2D D = RootTravel(Clip, T0, T1, bLoop);
		const FVector W = FRotator(0.f, Yaw, 0.f).RotateVector(FVector(D.X, D.Y, 0.f));
		RootMotionParams.Set(FTransform(W / MovementTickTime));
	}
	SetTime(GetTime() + SimulationTime);
}

FRootMotionSource* FRootMotionSource_FDClip::Clone() const { return new FRootMotionSource_FDClip(*this); }

bool FRootMotionSource_FDClip::Matches(const FRootMotionSource* Other) const
{
	if (!FRootMotionSource::Matches(Other)) return false;
	const FRootMotionSource_FDClip* O = static_cast<const FRootMotionSource_FDClip*>(Other);
	return Clip == O->Clip && FMath::IsNearlyEqual(Rate, O->Rate) && FMath::IsNearlyEqual(Yaw, O->Yaw) && bLoop == O->bLoop;
}

bool FRootMotionSource_FDClip::MatchesAndHasSameState(const FRootMotionSource* Other) const
{
	return FRootMotionSource::MatchesAndHasSameState(Other) && Matches(Other);
}

bool FRootMotionSource_FDClip::UpdateStateFrom(const FRootMotionSource* SourceToTakeStateFrom, bool bMarkForSimulatedCatchup)
{
	return FRootMotionSource::UpdateStateFrom(SourceToTakeStateFrom, bMarkForSimulatedCatchup);
}

bool FRootMotionSource_FDClip::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
	if (!FRootMotionSource::NetSerialize(Ar, Map, bOutSuccess)) return false;
	Ar << Rate; Ar << Yaw; Ar << bLoop;
	UObject* O = Clip.Get();
	bOutSuccess = Map ? Map->SerializeObject(Ar, UAnimSequence::StaticClass(), O) : true;
	if (Ar.IsLoading()) Clip = Cast<UAnimSequence>(O);
	return true;
}

UScriptStruct* FRootMotionSource_FDClip::GetScriptStruct() const { return FRootMotionSource_FDClip::StaticStruct(); }

FString FRootMotionSource_FDClip::ToSimpleString() const
{
	return FString::Printf(TEXT("[ID:%u]FRootMotionSource_FDClip %s %s"), LocalID, *InstanceName.GetPlainNameString(), Clip ? *Clip->GetName() : TEXT("none"));
}

void FRootMotionSource_FDClip::AddReferencedObjects(FReferenceCollector& Collector)
{
	Collector.AddReferencedObject(Clip);
	FRootMotionSource::AddReferencedObjects(Collector);
}

// ------------------------------------------------------------------------------------------------ the run-up's glide (a showcase)
FRootMotionSource_FDGlide::FRootMotionSource_FDGlide()
{
	AccumulateMode = ERootMotionAccumulateMode::Override;
	FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::MaintainLastRootMotionVelocity;
}

FVector FRootMotionSource_FDGlide::At(float T) const
{
	const FVector D = To - From; const float L = D.Size2D();
	if (Duration <= UE_SMALL_NUMBER || L < 0.1f) return To;
	const float S = FMath::Clamp(T / Duration, 0.f, 1.f);
	// a cubic Hermite in path fraction: h(0) = 0, h(1) = 1, h'(0) = V0 Dur / L, h'(1) = V1 Dur / L
	const float M0 = V0 * Duration / L, M1 = V1 * Duration / L;
	const float S2 = S * S, S3 = S2 * S;
	const float Hh = (-2.f * S3 + 3.f * S2) + (S3 - 2.f * S2 + S) * M0 + (S3 - S2) * M1;
	return From + D * Hh;
}

void FRootMotionSource_FDGlide::PrepareRootMotion(float SimulationTime, float MovementTickTime, const ACharacter& Character, const UCharacterMovementComponent& MoveComponent)
{
	RootMotionParams.Clear();
	if (MovementTickTime > UE_SMALL_NUMBER)
	{
		// the path from where the capsule is now to where it should be at the end of this tick: a drift (a step off the floor) is taken up
		const FVector Now = Character.GetActorLocation();
		FVector W = At(GetTime() + SimulationTime) - Now; W.Z = 0.f;
		RootMotionParams.Set(FTransform(W / MovementTickTime));
	}
	SetTime(GetTime() + SimulationTime);
}

FRootMotionSource* FRootMotionSource_FDGlide::Clone() const { return new FRootMotionSource_FDGlide(*this); }

bool FRootMotionSource_FDGlide::Matches(const FRootMotionSource* Other) const
{
	if (!FRootMotionSource::Matches(Other)) return false;
	const FRootMotionSource_FDGlide* O = static_cast<const FRootMotionSource_FDGlide*>(Other);
	return From.Equals(O->From, 0.1f) && To.Equals(O->To, 0.1f) && FMath::IsNearlyEqual(V0, O->V0) && FMath::IsNearlyEqual(V1, O->V1);
}

bool FRootMotionSource_FDGlide::MatchesAndHasSameState(const FRootMotionSource* Other) const { return FRootMotionSource::MatchesAndHasSameState(Other) && Matches(Other); }

bool FRootMotionSource_FDGlide::UpdateStateFrom(const FRootMotionSource* SourceToTakeStateFrom, bool bMarkForSimulatedCatchup)
{
	return FRootMotionSource::UpdateStateFrom(SourceToTakeStateFrom, bMarkForSimulatedCatchup);
}

bool FRootMotionSource_FDGlide::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
	if (!FRootMotionSource::NetSerialize(Ar, Map, bOutSuccess)) return false;
	Ar << From; Ar << To; Ar << V0; Ar << V1;
	bOutSuccess = true; return true;
}

UScriptStruct* FRootMotionSource_FDGlide::GetScriptStruct() const { return FRootMotionSource_FDGlide::StaticStruct(); }

FString FRootMotionSource_FDGlide::ToSimpleString() const { return FString::Printf(TEXT("[ID:%u]FRootMotionSource_FDGlide %s"), LocalID, *InstanceName.GetPlainNameString()); }

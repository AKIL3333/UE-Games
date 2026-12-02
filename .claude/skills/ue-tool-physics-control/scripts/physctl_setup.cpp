// physctl_setup.cpp -- Physics Control on an animated character: the upper body is simulated and pulled back to the animation,
// the legs and pelvis stay on the animation. Paste into your character code (UE 5.4+ Physics Control plugin).
//   .uproject: PhysicsControl plugin.   Build.cs: "PhysicsControl", "PhysicsCore".
//   Needs a physics asset with bodies on the controlled limbs (references/setup.md section 2; physasset_create.cpp).
//   Bone names are UE mannequin / MPFB names: map them per rig (references/setup.md section 4).
#include "PhysicsControlComponent.h"
#include "PhysicsControlData.h"
#include "PhysicsControlLimbData.h"
#include "Components/SkeletalMeshComponent.h"

enum class EPhysCtlPreset : uint8 { Firm, Stiff, Soft };

// Firm (start here): world-space 2/2, parent-space 8: heads knocked ~8 cm, back within 3 cm in ~0.35 s.
// Stiff: 4/4/12: ~4 cm, back in ~0.18 s (barely reads at a distance). Soft: 1.5/1.5/6: knocked further, stays out of pose.
UPhysicsControlComponent* SetupPhysicsControl(USkeletalMeshComponent* SK, EPhysCtlPreset Preset = EPhysCtlPreset::Firm)
{
	AActor* Owner = SK ? SK->GetOwner() : nullptr;
	if (!Owner) return nullptr;
	SK->SetCollisionProfileName(TEXT("Ragdoll"));
	SK->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);

	UPhysicsControlComponent* PCC = NewObject<UPhysicsControlComponent>(Owner, TEXT("PhysicsControl"));
	PCC->RegisterComponent();
	Owner->AddInstanceComponent(PCC);
	PCC->AddTickPrerequisiteComponent(SK);                    // targets from this frame's pose

	TArray<FPhysicsControlLimbSetupData> Limbs;
	auto Limb = [&Limbs](const TCHAR* Name, const TCHAR* StartBone, bool bIncludeParent)
	{
		FPhysicsControlLimbSetupData L; L.LimbName = Name; L.StartBone = StartBone; L.bIncludeParentBone = bIncludeParent; Limbs.Add(L);
	};
	// ORDER MATTERS: each limb takes every body below its start bone that an earlier limb has not taken. Listed first, the spine
	// takes the head and both arms, and the arm limbs come out empty. Arms, head and legs first, the spine last.
	Limb(TEXT("ArmLeft"), TEXT("clavicle_l"), false);
	Limb(TEXT("ArmRight"), TEXT("clavicle_r"), false);
	Limb(TEXT("Head"), TEXT("neck_01"), false);
	Limb(TEXT("LegLeft"), TEXT("thigh_l"), false);
	Limb(TEXT("LegRight"), TEXT("thigh_r"), false);
	Limb(TEXT("Spine"), TEXT("spine_01"), true);          // includes the pelvis

	const float Ws = Preset == EPhysCtlPreset::Stiff ? 4.f : Preset == EPhysCtlPreset::Soft ? 1.5f : 2.f;
	const float Ps = Preset == EPhysCtlPreset::Stiff ? 12.f : Preset == EPhysCtlPreset::Soft ? 6.f : 8.f;
	FPhysicsControlData WS; WS.LinearStrength = Ws; WS.AngularStrength = Ws;
	FPhysicsControlData PS; PS.LinearStrength = 0.f; PS.AngularStrength = Ps;
	FPhysicsControlModifierData BM; BM.MovementType = EPhysicsMovementType::Simulated;

	FPhysicsControlNames AllWS, AllPS, AllBM;
	TMap<FName, FPhysicsControlNames> LimbWS, LimbPS, LimbBM;      // per-limb names: use these, named sets differ by rig
	const bool bOk = PCC->CreateControlsAndBodyModifiersFromLimbBones(AllWS, LimbWS, AllPS, LimbPS, AllBM, LimbBM, SK, Limbs, WS, PS, BM);
	FString PerLimb;
	for (const auto& KV : LimbBM) PerLimb += FString::Printf(TEXT(" %s=%d"), *KV.Key.ToString(), KV.Value.Names.Num());
	UE_LOG(LogTemp, Log, TEXT("PHYSCTL created=%d worldspace=%d parentspace=%d bodies=%d per_limb:%s"), bOk ? 1 : 0,
		AllWS.Names.Num(), AllPS.Names.Num(), AllBM.Names.Num(), *PerLimb);   // an arm limb with 0 bodies: the limb order is wrong

	// legs and pelvis stay on the animation (kinematic) AND are drawn from it (physics blend weight 0). Kinematic alone leaves their
	// blend at 1, so the drawn legs follow bodies that trail the pose by a frame (feet drawn up to 33 cm off where they were placed)
	TArray<FName> Kin;
	for (const TCHAR* LegName : { TEXT("LegLeft"), TEXT("LegRight") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(LegName))) Kin.Append(N->Names);
	for (const FName& B : AllBM.Names)
		if (B.ToString().Contains(TEXT("pelvis"))) Kin.AddUnique(B);
	for (const FName& B : Kin) PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Kinematic);
	PCC->SetBodyModifiersPhysicsBlendWeight(Kin, 0.f);

	// arms: no world-space hold; a firmer parent-space spring (at the trunk's 8 the arms hang ~16 cm off the animation standing)
	for (const TCHAR* ArmName : { TEXT("ArmLeft"), TEXT("ArmRight") })
	{
		if (const FPhysicsControlNames* N = LimbWS.Find(FName(ArmName)))
			for (const FName& C : N->Names) PCC->SetControlEnabled(C, false);
		if (const FPhysicsControlNames* N = LimbPS.Find(FName(ArmName)))
		{
			FPhysicsControlData A = PS; A.AngularStrength = FMath::Max(Ps, 32.f);
			for (const FName& C : N->Names) PCC->SetControlData(C, A);
		}
	}
	return PCC;
}

// While the hands must stay on a hold (a grip, a ledge, a block being pushed), draw the trunk and arms from the animation so IK
// can place the hands (0). While the hands work loosely (shoving, carrying), let the simulation show through (~0.55).
void SetUpperBodyBlend(UPhysicsControlComponent* PCC, const TArray<FName>& UpperBodies, float Blend)
{
	if (PCC) PCC->SetBodyModifiersPhysicsBlendWeight(UpperBodies, Blend);
}

// A hit applied too early lands on a still-kinematic body and does nothing: keep it until the chest simulates. A push or bump
// reads better spread over three frames (call with a third of the impulse on three ticks) than as one spike.
// Call every tick with the pending hit (bPending cleared once applied).
void ApplyHitImpulse(USkeletalMeshComponent* SK, FName ChestBone, FName HitBone, const FVector& Impulse, bool& bPending)
{
	if (!bPending || !SK || !SK->IsSimulatingPhysics(ChestBone)) return;
	SK->AddImpulse(Impulse, HitBone, /*bVelChange=*/false);
	bPending = false;
}

// Animals and other non-human rigs: blend the simulation in only for a hit, then back out. Always on, a simulated chest jointed to
// kinematic legs (on many quadruped rigs the shoulders hang from the neck) shakes the front. Call every tick; HitAge = seconds since
// the last hit (set to 0 when one lands). 0.07 s in, held to 0.55 s, 0.45 s out, smoothstepped.
void StepHitOnlyBlend(UPhysicsControlComponent* PCC, const TArray<FName>& SimBodies, float HitAge, float& InOutBlend)
{
	if (!PCC) return;
	const float W = HitAge < 0.07f ? HitAge / 0.07f : HitAge < 0.55f ? 1.f : FMath::Max(0.f, 1.f - (HitAge - 0.55f) / 0.45f);
	const float Wb = W * W * (3.f - 2.f * W);
	if (FMath::Abs(Wb - InOutBlend) > 1e-3f || (Wb == 0.f && InOutBlend != 0.f))
	{
		PCC->SetBodyModifiersPhysicsBlendWeight(SimBodies, Wb);
		InOutBlend = Wb;
	}
}

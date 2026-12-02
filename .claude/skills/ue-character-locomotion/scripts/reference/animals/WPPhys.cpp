// Physics Control on every animal (ue-tool-physics-control; the build skill log). The spine, neck, head and tail are simulated bodies pulled
// back to the gait's pose by spring controls; the legs and the pelvis stay kinematic (the gait engine plants the paws: a simulated leg would
// slide them). A pup's pounce, a splash landing, the log's jolt, the tug's yank and a deer's strike arrive as impulses on those bodies, queued
// until the chest reports it simulates (the skill's trap). The tail has no world-space control, only parent-space: it trails and swings with
// its own inertia. A deer brought down goes to a full ragdoll (the skill: "use a full ragdoll only for falls").
#include "WPAnimal.h"
#include "WPCharMove.h"
#include "WPCommon.h"
#include "WPGaitImpl.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "PhysicsControlComponent.h"
#include "PhysicsControlData.h"
#include "PhysicsControlLimbData.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

void AWPAnimal::SetupPhysicsControl()
{
	if (WP::Has(TEXT("wpnopcc"))) return;
	FWPGaitImpl& I = *Impl;
	USkeletalMeshComponent* SK = GetMesh();
	if (!SK || !SK->GetPhysicsAsset()) { UE_LOG(LogWP, Warning, TEXT("WP_PROBLEM no physics asset on %s: Physics Control off"), *GetName()); return; }
	SK->SetCollisionProfileName(TEXT("Ragdoll"));
	SK->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	SK->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);              // its capsule (and the others') never push its own bodies
	SK->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);       // the world reaches it through Knock(), not as contacts
	SK->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Ignore);
	SK->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Ignore);
	SK->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	SK->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	SK->SetGenerateOverlapEvents(false);
	SK->RecreatePhysicsState();
	UPhysicsControlComponent* PCC = NewObject<UPhysicsControlComponent>(this, TEXT("PhysicsControl"));
	PCC->RegisterComponent(); AddInstanceComponent(PCC); BuildExtras.Add(PCC);
	PCC->AddTickPrerequisiteComponent(SK);                                 // targets from this frame's pose
	I.PCC = PCC;
	TArray<FPhysicsControlLimbSetupData> Limbs;
	auto Limb = [&Limbs](const TCHAR* Name, const TCHAR* Start, bool bParent) { FPhysicsControlLimbSetupData L; L.LimbName = Name; L.StartBone = Start; L.bIncludeParentBone = bParent; Limbs.Add(L); };
	// the limbs before the spine (each takes the bodies below its start bone that an earlier limb has not: the project rules, the football build):
	// the forelegs hang from the neck in this rig, so they come before the head too
	Limb(TEXT("LegFL"), TEXT("L_Clavicle"), false); Limb(TEXT("LegFR"), TEXT("R_Clavicle"), false);
	Limb(TEXT("LegHL"), TEXT("L_Thigh"), false); Limb(TEXT("LegHR"), TEXT("R_Thigh"), false);
	Limb(TEXT("Tail"), TEXT("Tail"), false); Limb(TEXT("Head"), TEXT("Neck"), false); Limb(TEXT("Spine"), TEXT("Spine"), true);
	const bool bSoft = Kind == EWPKind::Pup;                              // pups: the soft preset (knocked further, slower back: they tumble)
	FPhysicsControlData WS; WS.LinearStrength = bSoft ? 1.6f : 4.f; WS.AngularStrength = bSoft ? 1.6f : 4.f;
	FPhysicsControlData PS; PS.LinearStrength = 0.f; PS.AngularStrength = bSoft ? 6.f : 12.f;
	FPhysicsControlModifierData BM; BM.MovementType = EPhysicsMovementType::Simulated;
	// no contacts between the bodies Physics Control drives (knocks arrive as impulses): the simulated chest, neck and head met the
	// kinematic shoulder and leg bodies the gait moves every frame, and the front shook (measured: the wolf's chest zig-zagged in 869 frames
	// of 2700 on the move, 31 with Physics Control off; the deer's longer bodies kept clear)
	if (!WP::Has(TEXT("wpoldpcc"))) BM.CollisionType = ECollisionEnabled::NoCollision;
	FPhysicsControlNames AllWS, AllPS, AllBM; TMap<FName, FPhysicsControlNames> LimbWS, LimbPS, LimbBM;
	const bool bOk = PCC->CreateControlsAndBodyModifiersFromLimbBones(AllWS, LimbWS, AllPS, LimbPS, AllBM, LimbBM, SK, Limbs, WS, PS, BM);
	for (const TCHAR* Leg : { TEXT("LegFL"), TEXT("LegFR"), TEXT("LegHL"), TEXT("LegHR") })
	{
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(Leg))) for (const FName& B : N->Names) PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Kinematic);
		if (const FPhysicsControlNames* N = LimbWS.Find(FName(Leg))) for (const FName& C : N->Names) PCC->SetControlEnabled(C, false);
		if (const FPhysicsControlNames* N = LimbPS.Find(FName(Leg))) for (const FName& C : N->Names) PCC->SetControlEnabled(C, false);
	}
	for (const FName& B : AllBM.Names) if (B.ToString().Contains(TEXT("Pelvis"))) PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Kinematic);
	if (!WP::Has(TEXT("wpoldpcc"))) PCC->SetBodyModifiersCollisionType(AllBM.Names, ECollisionEnabled::NoCollision);
	// the kinematic legs and pelvis are drawn from the animation, never from their bodies: left at the default physics blend of 1 the drawn
	// legs followed bodies that trail the pose by a frame and swing wide (measured: the wolf's forepaws drawn up to 33 cm out to the side of
	// where the gait put them, "legs drifting left right"; with Physics Control off they matched to 0.1 cm)
	if (!WP::Has(TEXT("wpoldlegblend")))
	{
		TArray<FName> Kin;
		for (const TCHAR* Leg : { TEXT("LegFL"), TEXT("LegFR"), TEXT("LegHL"), TEXT("LegHR") }) if (const FPhysicsControlNames* N = LimbBM.Find(FName(Leg))) Kin.Append(N->Names);
		for (const FName& B : AllBM.Names) if (B.ToString().Contains(TEXT("Pelvis"))) Kin.AddUnique(B);
		PCC->SetBodyModifiersPhysicsBlendWeight(Kin, 0.f);
	}
	// the tail: no world-space hold, a parent-space spring a little softer than the spine's: it trails a turn and swings on a stop
	if (const FPhysicsControlNames* N = LimbWS.Find(TEXT("Tail"))) for (const FName& C : N->Names) PCC->SetControlEnabled(C, false);
	if (const FPhysicsControlNames* N = LimbPS.Find(TEXT("Tail")))
	{ FPhysicsControlData T = PS; T.AngularStrength = bSoft ? 3.5f : 6.f; T.AngularDampingRatio = 0.7f; for (const FName& C : N->Names) PCC->SetControlData(C, T); }
	for (const TCHAR* L3 : { TEXT("Spine"), TEXT("Head") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(L3))) for (const FName& B : N->Names) if (!B.ToString().Contains(TEXT("Pelvis"))) I.UpperBM.AddUnique(B);
	if (const FPhysicsControlNames* N = LimbBM.Find(TEXT("Tail"))) I.TailBM = N->Names;
	const UPhysicsAsset* PA = SK->GetPhysicsAsset();
	for (const TCHAR* L2 : { TEXT("Spine"), TEXT("Head"), TEXT("Tail") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(L2)))
			for (const FName& B : N->Names)
				for (const USkeletalBodySetup* BS : PA->SkeletalBodySetups)
				{
					if (!BS) continue;
					const FString Mn = B.ToString(), Bn = BS->BoneName.ToString();
					if ((Mn == Bn || Mn.StartsWith(Bn + TEXT("_"))) && !Bn.Contains(TEXT("Pelvis"))) I.SimBones.AddUnique(BS->BoneName);
				}
	for (const TCHAR* C : { TEXT("Spine2"), TEXT("Spine1"), TEXT("Spine") }) if (I.SimBones.Contains(FName(C))) { I.Chest = FName(C); break; }
	I.HeadB = I.SimBones.Contains(FName(TEXT("Head"))) ? FName(TEXT("Head")) : I.Chest;
	FString Bodies; for (const FName& B : I.SimBones) Bodies += B.ToString() + TEXT(" ");
	UE_LOG(LogWP, Display, TEXT("WP_PHYSCTL %s created=%d worldspace=%d parentspace=%d bodies=%d chest=%s simulated: %s"), *GetName(), bOk ? 1 : 0, AllWS.Names.Num(), AllPS.Names.Num(), AllBM.Names.Num(), *I.Chest.ToString(), *Bodies);
}

void AWPAnimal::Knock(const FVector& Impulse, const FName& Bone)
{
	FWPGaitImpl& I = *Impl;
	FName Best = Bone;
	if (Best.IsNone() || !I.SimBones.Contains(Best)) Best = I.Chest;
	if (Best.IsNone()) return;
	I.PendingImpulse += Impulse; I.PendingBone = Best; I.bPendingHit = true; ++Knocks; I.HitT = 0.f;
}

void AWPAnimal::Ragdoll(const FVector& Impulse)
{
	if (bRagdoll) return;
	FWPGaitImpl& I = *Impl; USkeletalMeshComponent* SK = GetMesh();
	bRagdoll = true; SetAct(EWPAct::Fall);
	GetCharacterMovement()->DisableMovement(); GetCharacterMovement()->StopMovementImmediately();
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// the whole body falls under its own weight onto the meadow: its bodies now meet the ground
	SK->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block); SK->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	if (I.PCC)
	{
		TArray<FName> All = I.PCC->GetAllBodyModifierNames();
		for (const FName& B : All) I.PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Simulated);
		I.PCC->SetBodyModifiersCollisionType(All, ECollisionEnabled::QueryAndPhysics);      // a fallen body meets the ground
		I.PCC->SetBodyModifiersPhysicsBlendWeight(All, 1.f); I.HitT = -1e6f;
		TArray<FName> Ctl = I.PCC->GetAllControlNames();
		for (const FName& C : Ctl) I.PCC->SetControlEnabled(C, false);
	}
	SK->SetAllBodiesSimulatePhysics(true); SK->SetSimulatePhysics(true); SK->WakeAllRigidBodies();
	SK->AddImpulse(Impulse, I.Chest.IsNone() ? NAME_None : I.Chest, false);
	UE_LOG(LogWP, Display, TEXT("WP_RAGDOLL %s impulse=(%.0f %.0f %.0f)"), *GetName(), Impulse.X, Impulse.Y, Impulse.Z);
}

void AWPAnimal::StepPhysics(float Dt)
{
	FWPGaitImpl& I = *Impl; if (!I.PCC || bRagdoll) return;
	USkeletalMeshComponent* SK = GetMesh();
	// a shove into a loose body (the movement component's impact): the chest takes it
	UWPCharMove* M = Move();
	if (M->BumpTime > I.LastBumpT && !I.Chest.IsNone())
	{
		I.LastBumpT = M->BumpTime;
		Knock(M->BumpN.GetSafeNormal2D() * FMath::Clamp(M->BumpSpeed * 0.35f, 40.f, 180.f) * SK->GetBoneMass(I.Chest), I.Chest);
	}
	// a landing: the spine and head take the weight (the legs are the gait's)
	if (LandT == 0.f && LandSpeed > 250.f && !I.Chest.IsNone())
		Knock(FVector(0, 0, -FMath::Clamp(LandSpeed - 250.f, 0.f, 600.f) * 0.7f) * SK->GetBoneMass(I.Chest), I.Chest);
	// the drawn body is the animation; Physics Control's simulation is blended in for a hit (a pounce, a landing, the tug's yank, the log's
	// jolt), held while it plays out and eased back out. Blended in all the time, its spring-held chest and neck (on these rigs the shoulders
	// and forelegs hang from the neck, kinematic) shook the front: an earlier take's wolf chest zig-zagged in 869 frames, 31 with it off
	if (!WP::Has(TEXT("wpoldpcc")))
	{
		I.HitT += Dt;
		const float W = I.HitT < 0.07f ? I.HitT / 0.07f : I.HitT < 0.55f ? 1.f : FMath::Max(0.f, 1.f - (I.HitT - 0.55f) / 0.45f);
		const float Wb = W * W * (3.f - 2.f * W);
		if (FMath::Abs(Wb - I.PhysBlend) > 1e-3f || (Wb == 0.f && I.PhysBlend != 0.f))
		{
			I.PhysBlend = Wb;
			TArray<FName> Names = I.UpperBM; Names.Append(I.TailBM);
			I.PCC->SetBodyModifiersPhysicsBlendWeight(Names, Wb);
		}
	}
	if (I.bPendingHit && !I.Chest.IsNone() && SK->IsSimulatingPhysics(I.Chest))
	{
		SK->AddImpulse(I.PendingImpulse, I.PendingBone.IsNone() ? I.Chest : I.PendingBone, false);
		I.bPendingHit = false; I.PendingImpulse = FVector::ZeroVector;
	}
}

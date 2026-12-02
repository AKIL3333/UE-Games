// The animals (see WPAnimal.h): setup, input, the gait engine and the pose layers. Physics Control is in WPPhys.cpp.
#include "WPAnimal.h"
#include "WPCharMove.h"
#include "WPQuadAnim.h"
#include "WPCommon.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "ReferenceSkeleton.h"
#include "WPGaitImpl.h"
#include "WPAudio.h"
#include "WPGameMode.h"
#include "WPSet.h"

AWPAnimal::AWPAnimal(const FObjectInitializer& OI) : Super(OI.SetDefaultSubobjectClass<UWPCharMove>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true; PrimaryActorTick.TickGroup = TG_PrePhysics;
	bUseControllerRotationYaw = bUseControllerRotationPitch = bUseControllerRotationRoll = false;
	JumpMaxHoldTime = 0.f; JumpMaxCount = 1;
	GetCapsuleComponent()->SetCollisionProfileName(TEXT("Pawn"));
	Impl = MakePimpl<FWPGaitImpl>();
}

AWPAnimal::~AWPAnimal() {}

UWPCharMove* AWPAnimal::Move() const { return Cast<UWPCharMove>(GetCharacterMovement()); }

void AWPAnimal::BeginPlay() { Super::BeginPlay(); }

void AWPAnimal::Setup(EWPKind InKind, AWPGameMode* InGame, int32 InIndex)
{
	Kind = InKind; Game = InGame; Index = InIndex;
	const TCHAR* Asset = Kind == EWPKind::Wolf ? TEXT("SK_Wolf") : Kind == EWPKind::Pup ? TEXT("SK_Pup") : Kind == EWPKind::Deer ? TEXT("SK_Deer") : TEXT("SK_DeerStag");
	USkeletalMesh* SM = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Chars/%s/%s.%s"), Asset, Asset, Asset));
	if (!SM) UE_LOG(LogWP, Error, TEXT("WP_PROBLEM no skeletal mesh %s"), Asset);
	const float R = 100.f * (Kind == EWPKind::Wolf ? WPPlan::WolfCapsuleR : Kind == EWPKind::Pup ? WPPlan::PupCapsuleR : WPPlan::DeerCapsuleR);
	const float Hh = 100.f * (Kind == EWPKind::Wolf ? WPPlan::WolfCapsuleHalf : Kind == EWPKind::Pup ? WPPlan::PupCapsuleHalf : WPPlan::DeerCapsuleHalf);
	GetCapsuleComponent()->SetCapsuleSize(R, FMath::Max(R, Hh), true);      // not InitCapsuleSize (constructor only): it leaves the physics shape at the default size
	USkeletalMeshComponent* SK = GetMesh();
	SK->SetSkeletalMesh(SM);
	SK->SetAnimInstanceClass(UWPQuadAnim::StaticClass());
	// the rig faces its component's +Y (Blender's -Y): turned so it faces the actor's +X; its paws (z 0) at the capsule's foot
	SK->SetRelativeLocationAndRotation(FVector(0, 0, -GetCapsuleComponent()->GetScaledCapsuleHalfHeight()), FRotator(0, -90.f, 0));
	BaseTranslationOffset = SK->GetRelativeLocation(); BaseRotationOffset = SK->GetRelativeRotation().Quaternion();
	// gameplay never reads a pose the camera can change (the project rules): full rate, always refreshed
	SK->bEnableUpdateRateOptimizations = false; SK->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	SK->SetCastShadow(true); SK->bCastDynamicShadow = true;
	SK->SetForcedLOD(1);                                     // LOD 0 always (the project rules: Interchange's automatic LODs drop thin parts)
	if (SM)
		for (int32 i = 0; i < SM->GetMaterials().Num(); ++i)
		{
			const FName Slot = SM->GetMaterials()[i].MaterialSlotName;
			if (UMaterialInterface* MI = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Materials/MI_%s.MI_%s"), *Slot.ToString(), *Slot.ToString())))
			{
				// the pups' coats differ: a darker one, a paler one, one warmer (a tint on their coat and fur)
				if (Kind == EWPKind::Pup && (Slot.ToString().Contains(TEXT("Coat")) || Slot.ToString().Contains(TEXT("Fur"))))
				{
					UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(MI, this);
					const FLinearColor Tints[3] = { FLinearColor(0.82f, 0.80f, 0.80f), FLinearColor(1.12f, 1.07f, 1.0f), FLinearColor(1.04f, 0.94f, 0.84f) };
					D->SetVectorParameterValue(TEXT("Tint"), Tints[Index % 3]); SK->SetMaterial(i, D);
				}
				else SK->SetMaterial(i, MI);
			}
			else UE_LOG(LogWP, Warning, TEXT("WP_PROBLEM no material MI_%s for %s"), *Slot.ToString(), Asset);
		}
	Anim = Cast<UWPQuadAnim>(SK->GetAnimInstance());
	if (!Anim) { SK->InitAnim(true); Anim = Cast<UWPQuadAnim>(SK->GetAnimInstance()); }
	MeasureSkeleton();
	// speeds of this body (cm/s): a wolf trots 3.8 m/s for hours, lopes 6.5, sprints 10.5; pups bound after her; deer flee at 9
	UWPCharMove* M = Move();
	switch (Kind)
	{
	case EWPKind::Wolf: WalkV = 150; TrotV = 380; LopeV = 650; SprintV = 1060; CrouchV = 150; break;
	case EWPKind::Pup: WalkV = 95; TrotV = 230; LopeV = 380; SprintV = 470; CrouchV = 80; M->JumpZVelocity = 330.f; M->MaxStepHeight = 18.f; M->Mass = 8.f; break;
	default: WalkV = 125; TrotV = 330; LopeV = 620; SprintV = 900; CrouchV = 100; M->MaxStepHeight = 36.f; M->Mass = 30.f; M->RotationRate = FRotator(0, 240, 0); break;
	}
	// the wolf and the pups travel the way they face (UWPCharMove::CalcVelocity); a pup's light body turns quicker
	M->bQuadSteer = Kind == EWPKind::Wolf || Kind == EWPKind::Pup;
	if (Kind == EWPKind::Pup && !WP::Has(TEXT("wpoldsteer"))) M->RotationRate = FRotator(0, 360, 0);
	M->MaxWalkSpeedCrouched = CrouchV; M->SetCrouchedHalfHeight(GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() * 0.72f);
	M->SetMovementMode(MOVE_Walking);
	Facing = GetActorRotation().Yaw;
	// tick order: the movement component moves the capsule, then this actor runs the gait (its paws planted against this frame's body),
	// then the mesh evaluates the pose and Physics Control follows it
	PrimaryActorTick.AddPrerequisite(M, M->PrimaryComponentTick);
	SK->PrimaryComponentTick.AddPrerequisite(this, PrimaryActorTick);
	SetupPhysicsControl();
	UE_LOG(LogWP, Display, TEXT("WP_ANIMAL %s #%d legH=%.0f body=%.0f hip=%.0f shoulder=%.0f halfw=%.0f anim=%d"), Asset, Index, LegH, BodyLen, HipX, ShoulderX, HalfW, Anim ? 1 : 0);
}

void AWPAnimal::MeasureSkeleton()
{
	const USkeletalMesh* SM = GetMesh()->GetSkeletalMeshAsset(); if (!SM) return;
	const FReferenceSkeleton& RS = SM->GetRefSkeleton(); const TArray<FTransform>& L = RS.GetRefBonePose();
	TArray<FTransform> CS; CS.SetNum(L.Num());
	for (int32 i = 0; i < L.Num(); ++i) { const int32 P = RS.GetParentIndex(i); CS[i] = P >= 0 ? L[i] * CS[P] : L[i]; }
	auto At = [&](const TCHAR* N) { const int32 i = RS.FindBoneIndex(FName(N)); return i >= 0 ? CS[i].GetLocation() : FVector::ZeroVector; };
	// component (+X left, +Y forward) -> actor (+X forward, +Y right)
	auto A = [](const FVector& C) { return FVector(C.Y, -C.X, C.Z); };
	const FVector Hl = A(At(TEXT("L_Thigh"))), Hr = A(At(TEXT("R_Thigh"))), Sl = A(At(TEXT("L_UpperArm"))), Sr = A(At(TEXT("R_UpperArm")));
	LegH = (Hl.Z + Hr.Z) * 0.5f; HipX = (Hl.X + Hr.X) * 0.5f; ShoulderX = (Sl.X + Sr.X) * 0.5f; BodyLen = ShoulderX - HipX; HalfW = FMath::Abs(Hl.Y - Hr.Y) * 0.5f;
	const TCHAR* Paw[4] = { TEXT("L_Finger0"), TEXT("R_Finger0"), TEXT("L_Toe0"), TEXT("R_Toe0") };
	for (int32 l = 0; l < 4; ++l) { const FVector P = A(At(Paw[l])); Impl->Rest[l] = FVector(P.X, P.Y, 0.f); }
	Impl->HeadRest = A(At(TEXT("Head")));
	Impl->RunDrop = Kind == EWPKind::Pup ? 0.18f : Kind == EWPKind::Wolf ? 0.15f : 0.07f;      // wolves and pups run low, on bent legs (a long, ground-covering stride)
	// each leg's reach window: the wrist (hand) or hock (foot) must stay within 0.97 of the two bones above it from the shoulder or hip,
	// with the body lowered by RunDrop of its leg height; for a foreleg the shoulder blade's swing (WPQuadAnim: up to 22 deg about the
	// clavicle) carries the shoulder joint forward and back too
	const TCHAR* Ch[4][5] = { { TEXT("L_Clavicle"), TEXT("L_UpperArm"), TEXT("L_Forearm"), TEXT("L_Hand"), TEXT("L_Finger0") },
		{ TEXT("R_Clavicle"), TEXT("R_UpperArm"), TEXT("R_Forearm"), TEXT("R_Hand"), TEXT("R_Finger0") },
		{ nullptr, TEXT("L_Thigh"), TEXT("L_Calf"), TEXT("L_Foot"), TEXT("L_Toe0") }, { nullptr, TEXT("R_Thigh"), TEXT("R_Calf"), TEXT("R_Foot"), TEXT("R_Toe0") } };
	for (int32 l = 0; l < 4; ++l)
	{
		const FVector J0 = A(At(Ch[l][1])), J1 = A(At(Ch[l][2])), P2 = A(At(Ch[l][3])), P3 = A(At(Ch[l][4]));
		const float R = 0.97f * ((J1 - J0).Size() + (P2 - J1).Size());
		const float Dz = (J0.Z - LegH * Impl->RunDrop) - P2.Z, Dy = J0.Y - P2.Y;
		float H = FMath::Sqrt(FMath::Max(0.f, R * R - Dz * Dz - Dy * Dy));
		if (Ch[l][0]) { const FVector C0 = A(At(Ch[l][0])); H += FMath::Abs(J0.Z - C0.Z) * FMath::Sin(FMath::DegreesToRadians(22.f)) * 0.8f; }
		Impl->Win[l] = FVector2D(J0.X - H - P2.X, J0.X + H - P2.X);
	}
	UE_LOG(LogWP, Display, TEXT("WP_REACH %s fore [%.0f %.0f] hind [%.0f %.0f] cm"), *GetName(), Impl->Win[0].X, Impl->Win[0].Y, Impl->Win[2].X, Impl->Win[2].Y);
}

FVector AWPAnimal::RestFootC(int32 Leg) const { return Impl->Rest[Leg]; }

void AWPAnimal::PawSound(int32 Leg, const FVector& At, float Level)
{
	// the footfalls for the film's soundtrack (WPAudio's event log): four recorded paw steps in turn; the pups' softer and half as often;
	// the deer's are the hooves layer while they run
	if (!Game || !Game->Audio || Kind == EWPKind::Deer || Kind == EWPKind::Stag) return;
	if (Kind == EWPKind::Pup && (Steps % 2)) return;
	Game->Audio->Play(FString::Printf(TEXT("paw_%d"), 1 + (Steps + Leg) % 4), At, Kind == EWPKind::Pup ? Level * 0.45f : Level);
}

void AWPAnimal::Tick(float Dt)
{
	Super::Tick(Dt);
	if (bRagdoll || Dt <= 0.f) return;
	StepGait(Dt); SeatMesh(); StepPose(Dt); StepPhysics(Dt);
}

void AWPAnimal::SeatMesh()
{
	USkeletalMeshComponent* SK = GetMesh(); if (!SK || bRagdoll) return;
	const bool bOld = WP::Has(TEXT("wpoldmotion"));
	// on the capsule's foot whatever the capsule's height (crouched or not), turned to the drawn yaw (the rig faces its component's +Y)
	const float Z = -GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float YawOff = bOld ? 0.f : WP::DeltaDeg(GetActorRotation().Yaw, Facing);
	if (!bOld) SK->SetRelativeLocationAndRotation(FVector(0, 0, Z), FRotator(0.f, -90.f + YawOff, 0.f));
	BaseTranslationOffset = SK->GetRelativeLocation();
}

void AWPAnimal::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	SeatMesh();
}

void AWPAnimal::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	SeatMesh();
}

FVector AWPAnimal::BoneW(const FName& Bone) const { return GetMesh() ? GetMesh()->GetBoneLocation(Bone) : GetActorLocation(); }
FVector AWPAnimal::HeadW() const { return BoneW(TEXT("Head")); }
FVector AWPAnimal::Feet() const { return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight()); }

void AWPAnimal::ApplyInput(float Dt)
{
	if (bRagdoll) return;
	UWPCharMove* M = Move();
	FVector2D Mv = In.Move.GetClampedToMaxSize(1.f);
	if (!WP::Has(TEXT("wpoldmotion")))
	{
		// a sit or a howl is got up from before she walks, and a play bow holds still (measured: she ran on from the crossing in her sitting
		// pose for 3 s, upright like a meerkat): the stick moves her only once the pose is mostly down
		if (!Mv.IsNearlyZero(0.05f) && (Act == EWPAct::Sit || Act == EWPAct::Howl)) SetAct(EWPAct::Move);
		const float Up = FMath::Max3(SitW, HowlW, Act == EWPAct::Bow ? 1.f : BowW);
		Mv *= 1.f - WP::Smooth(0.12f, 0.35f, Up);
	}
	const float Top = In.bCrouch ? CrouchV : (In.bSprint ? SprintV : LopeV);
	M->GaitCap = FMath::Max(25.f, Top * Mv.Size());
	if (In.bCrouch && !bIsCrouched && M->IsMovingOnGround()) Crouch();
	else if (!In.bCrouch && bIsCrouched) UnCrouch();
	if (M->MovementMode == MOVE_Walking || M->MovementMode == MOVE_Falling || M->MovementMode == MOVE_Custom)   // the push and the tug read the stick too
		if (!Mv.IsNearlyZero()) AddMovementInput(FVector(Mv.X, Mv.Y, 0.f).GetSafeNormal(), 1.f);
}

// ------------------------------------------------------------------------------------------------ the gait engine
namespace
{
	// footfalls per gait (leg order LF RF LH RH): a lateral-sequence walk, a diagonal trot, a rotary gallop (left lead)
	const float OffWalk[4] = { 0.25f, 0.75f, 0.00f, 0.50f };
	const float OffTrot[4] = { 0.00f, 0.50f, 0.50f, 0.00f };
	const float OffGallop[4] = { 0.52f, 0.40f, 0.00f, 0.11f };
	const float DutyG[3] = { 0.64f, 0.45f, 0.30f };
	const float DutyGNew[3] = { 0.62f, 0.35f, 0.30f };      // a flying trot: the paws down for 0.35 of the stride
	float Circ(float a, float b, float c, const float W[3])
	{
		const float x = W[0] * FMath::Cos(2 * PI * a) + W[1] * FMath::Cos(2 * PI * b) + W[2] * FMath::Cos(2 * PI * c);
		const float y = W[0] * FMath::Sin(2 * PI * a) + W[1] * FMath::Sin(2 * PI * b) + W[2] * FMath::Sin(2 * PI * c);
		return FMath::Fmod(FMath::Atan2(y, x) / (2 * PI) + 1.f, 1.f);
	}
	float Frac(float x) { return x - FMath::FloorToFloat(x); }
	float Sm(float e0, float e1, float x) { return WP::Smooth(e0, e1, x); }
}

FVector FWPGaitImpl::Ground(const AWPAnimal* A, const FVector& P, FVector* N) const
{
	// the drawn ground under a point: the world's statics and the log (world-dynamic), never an animal; the height grid when nothing is hit.
	// Never a body that moves under the paw: the stick (an earlier take planted paws on it in the tug: 73 cm over and 71 cm into the ground as it
	// swung) and the log while it slides (the push: paws left 65 cm in the air as it moved off)
	FHitResult H; FCollisionObjectQueryParams Ob; Ob.AddObjectTypesToQuery(ECC_WorldStatic); Ob.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(WPFoot), true, A);
	if (!WP::Has(TEXT("wpoldmotion")) && A->Game && A->Game->Set)
	{
		if (A->Game->Set->Stick) Q.AddIgnoredComponent(A->Game->Set->Stick.Get());
		if (UStaticMeshComponent* Lg = A->Game->Set->Log) if (Lg->IsSimulatingPhysics() && Lg->GetPhysicsLinearVelocity().Size() > 3.f) Q.AddIgnoredComponent(static_cast<const UPrimitiveComponent*>(Lg));
	}
	const float Up = A->LegH * 1.1f;
	if (A->GetWorld()->LineTraceSingleByObjectType(H, P + FVector(0, 0, Up), P - FVector(0, 0, A->LegH * 2.2f), Ob, Q))
	{ if (N) *N = H.ImpactNormal; return H.ImpactPoint; }
	if (N) *N = WP::GroundN(P.X, P.Y);
	return FVector(P.X, P.Y, WP::GroundZ(P.X, P.Y));
}

FVector FWPGaitImpl::GroundNear(const AWPAnimal* A, const FVector& P, const FVector& Centre, FVector* N) const
{
	// a paw's ground; where that is far below what the body stands on (the edge of a stone in the stream, a rock step, a bank), the paw is
	// drawn in toward the body until it is on the same support (measured: a paw over a stone's edge found the stream bed a metre down and hung)
	FVector Nn; FVector G = Ground(A, P, &Nn);
	const float Drop = A->LegH * 0.35f;
	if (!WP::Has(TEXT("wpoldmotion")) && G.Z < Centre.Z - Drop)
	{
		FVector Best = G, BestN = Nn;
		for (const float K : { 0.75f, 0.5f, 0.3f, 0.12f, 0.f })
		{
			FVector Nk; const FVector Pk(FMath::Lerp(Centre.X, P.X, K), FMath::Lerp(Centre.Y, P.Y, K), P.Z);
			const FVector Gk = Ground(A, Pk, &Nk);
			if (Gk.Z >= Centre.Z - Drop) { Best = Gk; BestN = Nk; break; }
			if (Gk.Z > Best.Z) { Best = Gk; BestN = Nk; }      // none on the support: the highest found (a small stone's top)
		}
		G = Best; Nn = BestN;
	}
	if (N) *N = Nn;
	return G;
}

void AWPAnimal::StepGait(float Dt)
{
	if (Dt <= 0.f) return;
	FWPGaitImpl& I = *Impl; UWPCharMove* M = Move();
	const bool bOld = WP::Has(TEXT("wpoldmotion"));
	const FVector Loc = GetActorLocation(); const float ActorYaw = GetActorRotation().Yaw;
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	// the capsule's foot: continuous through a crouch (the capsule's centre drops by the half-height change)
	const FVector FootPt = Loc - FVector(0, 0, Half);
	// a teleport (the ending places the pack on the knoll): the gait starts again under the body where it now stands
	if (I.bInit && FVector::Dist(FootPt, I.PrevLoc) > 250.f) { I.bInit = false; SinceTeleport = 0; }
	if (!I.bInit) { Facing = ActorYaw; FacingV = 0.f; MomOff = MomOffV = FVector::ZeroVector; I.PrevVf = FVector::ZeroVector; I.Hz = I.HzV = 0.f; }
	// the drawn yaw follows the capsule's on a critically damped spring (a pup's lighter body turns quicker)
	if (bOld) { Facing = ActorYaw; FacingV = 0.f; }
	else
	{
		// carried by the capsule's own turn (up to what the body can turn in a step) and the spring takes only the rest: a spring alone trails a
		// steady turn by 2 x rate / w (measured: 60 deg behind a 300 deg/s turn, the drawn body sliding sideways, "the body drifting"); a snap
		// (a custom mode setting the facing) is still eased by the spring
		const bool bCarry = I.bInit && (Kind == EWPKind::Wolf || Kind == EWPKind::Pup) && !WP::Has(TEXT("wpoldsteer"));   // the deer's spring alone was right
		const float F0 = Facing, Cap = (Kind == EWPKind::Pup ? 420.f : 380.f) * Dt;
		if (bCarry)
		{
			// a turn the body can make in a step is carried whole; a snap (a hop's landing, the log walk lining her up) is left to the spring:
			// carried even in part it stepped the drawn body 17-20 deg in a frame
			const float Turn = WP::DeltaDeg(I.PrevActorYaw, ActorYaw);
			if (FMath::Abs(Turn) <= Cap) Facing += Turn;
		}
		WP::SpringDeg(Facing, FacingV, ActorYaw, Kind == EWPKind::Pup ? 11.f : 10.f, Dt);
		if (bCarry)
		{
			// and never more than that turn in one step, carry and spring together (a hop's 77 deg snap: 16.8 deg steps)
			const float Dd = WP::DeltaDeg(F0, Facing);
			if (FMath::Abs(Dd) > Cap) { Facing = F0 + FMath::Sign(Dd) * Cap; FacingV = FMath::Clamp(FacingV, -Cap / Dt, Cap / Dt); }
		}
		Facing = FRotator::NormalizeAxis(Facing);
	}
	I.PrevActorYaw = ActorYaw;
	const float Yaw = Facing;
	const FRotator YawR(0.f, Yaw, 0.f);
	auto RestW = [&](int32 l, const FVector& At, const FRotator& Rr) { return At + Rr.RotateVector(I.Rest[l]); };
	if (!I.bInit)
	{
		for (int32 l = 0; l < 4; ++l) { FVector N; Foot[l].Plant = Foot[l].Drawn = Foot[l].To = Foot[l].From = I.GroundNear(this, RestW(l, FootPt, YawR), FootPt, &N); Foot[l].Normal = N; Foot[l].bPlanted = true; Foot[l].bStepping = false; }
		I.PrevLoc = FootPt; I.PrevYaw = Yaw; I.bInit = true; I.WasAir = false;
	}
	FVector V = (FootPt - I.PrevLoc) / Dt; const float Vz = V.Z; V.Z = 0.f;
	if (V.Size() > 3000.f) V = FVector::ZeroVector;           // a teleport, not a speed
	YawRate = WP::DeltaDeg(I.PrevYaw, Yaw) / Dt; I.PrevLoc = FootPt; I.PrevYaw = Yaw;
	// the body's momentum: the part of the capsule's acceleration over what a body this size can do is taken up by the drawn body (it carries
	// on over its paws, or lags behind them) and eased back on a critically damped spring; on the ground only (in the air the arc is the leap's)
	if (!bOld)
	{
		const FVector Vf3(V.X, V.Y, Vz);
		const FVector A = (Vf3 - I.PrevVf) / Dt;
		const float Amax = Kind == EWPKind::Pup ? 1700.f : 2300.f;
		const FVector Ah(A.X, A.Y, 0.f);
		FVector Ex = Ah - Ah.GetClampedToMaxSize(Amax);
		// up and down: a landing, a take-off, a step up a rock (the movement component lifts the capsule 20-30 cm in one step) are carried by
		// the legs over a few frames (gravity's 980 cm/s2 passes untouched)
		Ex.Z = A.Z - FMath::Clamp(A.Z, -1500.f, 1500.f);
		MomOffV -= Ex * Dt;
		{
			FVector Hp(MomOff.X, MomOff.Y, 0.f), Hv(MomOffV.X, MomOffV.Y, 0.f);
			WP::Spring(Hp, Hv, FVector::ZeroVector, 8.5f, Dt);
			float Zp = MomOff.Z, Zv = MomOffV.Z; WP::Spring(Zp, Zv, 0.f, 9.f, Dt);
			MomOff = FVector(Hp.X, Hp.Y, Zp); MomOffV = FVector(Hv.X, Hv.Y, Zv);
		}
		const float Cap = LegH * 0.45f;
		const FVector Hh(MomOff.X, MomOff.Y, 0.f);
		if (Hh.Size() > Cap) { const FVector Dn = Hh.GetSafeNormal(); MomOff.X = Dn.X * Cap; MomOff.Y = Dn.Y * Cap; const float Out = FVector::DotProduct(MomOffV, Dn); if (Out > 0.f) MomOffV -= Dn * Out; }
		const float CapZ = LegH * 0.35f;
		if (FMath::Abs(MomOff.Z) > CapZ) { MomOff.Z = FMath::Sign(MomOff.Z) * CapZ; if (MomOffV.Z * MomOff.Z > 0.f) MomOffV.Z = 0.f; }
		I.PrevVf = Vf3;
	}
	else I.PrevVf = V;
	WP::Spring(I.YawRateS, I.YawRateV, YawRate, 9.f, Dt);
	Speed = V.Size();
	const float PrevS = SmoothSpeed; WP::Spring(SmoothSpeed, I.SpeedV, Speed, 12.f, Dt); Accel = (SmoothSpeed - PrevS) / Dt;
	const bool bSwim = M->IsPaddling();
	// walking the log (the beam mode) is on the ground: an earlier take drew every pup crossing it in the leap's air pose, paws never on the log
	const bool bAir = !bSwim && !M->IsMovingOnGround() && !M->IsCustom(EWPMove::Push) && !M->IsCustom(EWPMove::Tug) && !M->IsCustom(EWPMove::Hold) && (bOld || !M->IsCustom(EWPMove::Beam));
	bGrounded = !bAir && !bSwim; bInWater = bSwim;
	const float Vm = SmoothSpeed / 100.f, LegScale = FMath::Sqrt(70.f / FMath::Max(20.f, LegH));

	// ---- which gait (hysteresis), eased weights, footfalls, duty, stride frequency
	{
		const float WT = (WalkV + TrotV) * 0.5f * 0.85f, TG = (TrotV + LopeV) * 0.5f;
		int32 Want = I.Gait;
		if (I.Gait == 0 && SmoothSpeed > WT * 1.08f) Want = 1;
		if (I.Gait == 1 && SmoothSpeed < WT * 0.92f) Want = 0;
		if (I.Gait == 1 && SmoothSpeed > TG * 1.06f) Want = 2;
		if (I.Gait == 2 && SmoothSpeed < TG * 0.90f) Want = 1;
		if (Act == EWPAct::Stalk || Act == EWPAct::Push || Act == EWPAct::Tug) Want = 0;
		I.Gait = Want;
		for (int32 g = 0; g < 3; ++g) GaitW[g] = FMath::FInterpConstantTo(GaitW[g], g == I.Gait ? 1.f : 0.f, Dt, 3.0f);
		const float S = GaitW[0] + GaitW[1] + GaitW[2]; const float W[3] = { GaitW[0] / S, GaitW[1] / S, GaitW[2] / S };
		for (int32 l = 0; l < 4; ++l) Offs[l] = Circ(OffWalk[l], OffTrot[l], OffGallop[l], W);
		// the gallop's paws touch down for less of the stride the faster it goes (a sprint's duty is about a fifth)
		const float DutyGal = bOld ? DutyG[2] : FMath::Lerp(0.26f, 0.17f, FMath::Clamp((SmoothSpeed - (TrotV + LopeV) * 0.5f) / FMath::Max(1.f, SprintV - (TrotV + LopeV) * 0.5f), 0.f, 1.f));
		Duty = W[0] * (bOld ? DutyG[0] : DutyGNew[0]) + W[1] * (bOld ? DutyG[1] : DutyGNew[1]) + W[2] * DutyGal;
		if (Act == EWPAct::Stalk) Duty = 0.74f;
		if (Act == EWPAct::Push) Duty = 0.70f;
		const float F = W[0] * (0.55f + 0.5f * Vm) + W[1] * (1.35f + 0.17f * Vm) + W[2] * (1.9f + 0.07f * Vm);
		Freq = FMath::Max(0.55f, F * LegScale * (Act == EWPAct::Stalk ? 0.8f : 1.f));
		// a stance never longer than the leg can hold its paw for: half a stance ahead of the hip to half behind it, within ~0.95 of the
		// hip's height (an earlier take's trot asked 83 cm of a 65 cm leg, the gallop more: planted paws were dragged at up to 17 m/s)
		if (!bOld)
		{
			float Wmin = 1e6f; for (int32 l = 0; l < 4; ++l) Wmin = FMath::Min(Wmin, (I.Win[l].Y - I.Win[l].X) * 0.92f);
			// the cap keeps a stride slower than the film can read (CLAUDE.md: oscillations under ~6 Hz) and like the animal's own: past it
			// a fast gallop's stance outruns the leg by a few cm at its ends, hidden in the speed
			// a stride rate like the animal's own (an earlier take's 3.4 Hz wolf and 5 Hz pups swapped legs every two or three frames: legs flicking
			// left-right); past it a stance's ends outrun the leg by a few cm, hidden in the speed
			const float FMax = Kind == EWPKind::Pup ? 3.8f : Kind == EWPKind::Wolf ? 2.7f : 3.0f;
			Freq = FMath::Max(Freq, FMath::Min(FMax, SmoothSpeed * Duty / FMath::Max(10.f, Wmin)));
			// at the capped rate a stance can still outrun the leg (measured: the pups' 25 cm of reach against 30 cm of travel, the wolf's trot
			// 57 against 59): it ends early instead and the paws spend longer in the air, as a real gallop's duty falls with speed. Before, the
			// reach test cut nearly every stance short with a catch-up step, so the legs hopped about out of rhythm
			if (!WP::Has(TEXT("wpoldstride"))) Duty = FMath::Max(0.12f, FMath::Min(Duty, Wmin * 0.92f * Freq / FMath::Max(1.f, SmoothSpeed)));
		}
	}
	const bool bMoving = SmoothSpeed > 6.f || FMath::Abs(I.YawRateS) > 30.f;
	if (bMoving && bGrounded) Phase = Frac(Phase + Freq * Dt);
	const float LiftH = LegH * (GaitW[0] * 0.10f + GaitW[1] * 0.14f + GaitW[2] * 0.20f) * (Act == EWPAct::Stalk ? 0.8f : 1.f);
	const float Tst = Duty / Freq;

	if (bAir)
	{
		// ---- in the air: the legs reach and trail with the leap (body-relative), nothing planted
		AirT += Dt; I.WasAir = true; AirVel = FVector(V.X, V.Y, Vz);
		const float Desc = Sm(60.f, -220.f, Vz);
		for (int32 l = 0; l < 4; ++l)
		{
			const bool bF = l < 2; const float Side = I.Rest[l].Y;
			FVector Rel;
			if (bOld) Rel = bF ? FVector(ShoulderX + LegH * FMath::Lerp(0.48f, 0.30f, Desc), Side, LegH * FMath::Lerp(0.34f, 0.04f, Desc))
			                   : FVector(HipX - LegH * FMath::Lerp(0.42f, 0.10f, Desc), Side, LegH * FMath::Lerp(0.28f, 0.06f, Desc));
			// a leap's flight: rising, the forelegs tucked under the chest and the hind legs stretched back from the push-off; coming down, the
			// forelegs reach forward to land and the hind legs follow under and behind (an earlier take folded the hind legs forward under the belly)
			else Rel = bF ? FVector(ShoulderX + LegH * FMath::Lerp(0.12f, 0.40f, Desc), Side, LegH * FMath::Lerp(0.46f, 0.06f, Desc))
			              : FVector(HipX - LegH * FMath::Lerp(0.62f, 0.32f, Desc), Side, LegH * FMath::Lerp(0.24f, 0.16f, Desc));
			Foot[l].Drawn = FootPt + YawR.RotateVector(Rel); Foot[l].bPlanted = false; Foot[l].Normal = FVector::UpVector;
			Foot[l].Fold = bOld ? (bF ? FMath::Lerp(-35.f, -6.f, Desc) : FMath::Lerp(-50.f, -12.f, Desc))
			                    : (bF ? FMath::Lerp(-75.f, 2.f, Desc) : FMath::Lerp(-18.f, -28.f, Desc));
			Foot[l].Roll = 0.f;
		}
	}
	else if (bSwim)
	{
		// ---- swimming: a dog paddle; the forelegs circle under the chest, the hind legs kick slowly
		SwimPhase = Frac(SwimPhase + Dt * (0.9f + 0.9f * FMath::Clamp(SmoothSpeed / 150.f, 0.f, 1.f)));
		const float Wz = WaterZ > -1e5f ? WaterZ : Loc.Z;
		for (int32 l = 0; l < 4; ++l)
		{
			const bool bF = l < 2; const float Th = 2 * PI * (SwimPhase + (l % 2) * 0.5f + (bF ? 0.f : 0.25f));
			const float Side = I.Rest[l].Y;
			// a dog paddle: the forelegs circle forward and pull back under the chest, the hind legs kick out behind (an earlier take's hung straight
			// under the hips: she read as standing in the water)
			const bool bOldS = bOld;
			const FVector Rel = bF ? FVector(ShoulderX + LegH * (bOldS ? 0.18f + 0.22f * FMath::Cos(Th) : 0.28f + 0.20f * FMath::Cos(Th)), Side, 0.f)
			                       : FVector(HipX - LegH * (bOldS ? 0.05f + 0.15f * FMath::Cos(Th) : 0.42f + 0.16f * FMath::Cos(Th)), Side, 0.f);
			FVector P = FVector(Loc.X, Loc.Y, 0.f) + YawR.RotateVector(FVector(Rel.X, Rel.Y, 0.f));
			P.Z = Wz - LegH * (bOld ? (bF ? 0.70f : 0.85f) : (bF ? 0.92f : 1.02f)) + LegH * (bF ? 0.20f : 0.10f) * FMath::Sin(Th);
			Foot[l].Drawn = P; Foot[l].bPlanted = false; Foot[l].Normal = FVector::UpVector;
			Foot[l].Fold = bF ? -30.f - 45.f * FMath::Max(0.f, FMath::Sin(Th)) : -25.f; Foot[l].Roll = 0.f;
		}
		I.WasAir = true;
	}
	else
	{
		if (I.WasAir)
		{
			// landed (or climbed out): every paw is planted where it is drawn, on the ground under it
			for (int32 l = 0; l < 4; ++l) { FVector N; Foot[l].Plant = Foot[l].Drawn = Foot[l].To = I.GroundNear(this, Foot[l].Drawn, FootPt, &N); Foot[l].Normal = N; Foot[l].bPlanted = true; Foot[l].bStepping = false; Foot[l].bEarly = false; }
			LandT = 0.f; LandSpeed = -AirVel.Z; I.WasAir = false; AirT = 0.f;
		}
		LandT += Dt;
		const bool bNewSteps = !bOld;
		// every step a leg takes while moving stays on the stride's clock (measured: a third of a pup's leg frames were catch-up steps on their
		// own timers, the legs out of step with each other: "legs jittering")
		const bool bRhythm = bNewSteps && (Kind == EWPKind::Wolf || Kind == EWPKind::Pup) && !WP::Has(TEXT("wpoldrhythm"));   // the deer's were already right
		for (int32 l = 0; l < 4; ++l)
		{
			FWPFoot& Ft = Foot[l]; const bool bF = l < 2;
			const FVector RestNow = RestW(l, FootPt, YawR);
			// where this paw would land if it stepped now and touched down in T seconds (its rest spot then, plus half a stance of travel)
			auto LandIn = [&](float T, FVector* N) -> FVector
			{
				const FRotator PredR(0.f, Yaw + I.YawRateS * T, 0.f);
				// the stance runs from half a stance ahead of the middle of this leg's reach window to half behind it
				const float Mid = bOld ? 0.f : (I.Win[l].X + I.Win[l].Y) * 0.5f;
				const FVector L = RestW(l, FootPt + V * T, PredR) + PredR.Vector() * (Mid + SmoothSpeed * Tst * 0.5f);
				return I.GroundNear(this, L, FootPt, N);
			};
			if (bNewSteps && Ft.bStepping)
			{
				// ---- a step in progress (a settle when standing, a catch-up when the body outran a planted paw, the end of a swing the gait's
				// footfalls cut short): it finishes on its own arc whatever the phase does (an earlier take snapped such a paw to its target in a frame)
				Ft.Swing += Dt / FMath::Max(0.05f, Ft.SwingLen);
				const float s = FMath::Min(1.f, Ft.Swing);
				if (bMoving && s < 0.5f) { FVector N; Ft.To = LandIn((1.f - s) * Ft.SwingLen, &N); Ft.Normal = N; }
				Ft.Drawn = FMath::Lerp(Ft.From, Ft.To, s * s * (3 - 2 * s)) + FVector(0, 0, LegH * Ft.Lift * FMath::Sin(PI * s));
				Ft.Fold = (bF ? -40.f : -28.f) * FMath::Sin(PI * s); Ft.Roll = 0.f;
				if (s >= 1.f) { Ft.bStepping = false; Ft.bPlanted = true; FVector N; Ft.Plant = Ft.Drawn = I.GroundNear(this, Ft.To, FootPt, &N); Ft.Normal = N; ++Steps; PawSound(l, Ft.Plant, bMoving ? 0.5f : 0.4f); }
				continue;
			}
			auto StartStep = [&](const FVector& From, const FVector& To, float Len, float Lift)
			{ Ft.bStepping = true; Ft.bPlanted = false; Ft.Swing = 0.f; Ft.From = From; Ft.To = To; Ft.SwingLen = Len; Ft.Lift = Lift; Ft.Drawn = From; };
			if (!bMoving)
			{
				Ft.bEarly = false;
				// ---- standing: paws stay; one that has drifted from its rest spot (a turn on the spot, the end of a stride) steps back under
				// the body, one leg at a time, on a short arc
				if (!bNewSteps && Ft.bStepping)
				{
					Ft.Swing += Dt / 0.22f;
					const float s = FMath::Min(1.f, Ft.Swing);
					Ft.Drawn = FMath::Lerp(Ft.From, Ft.To, s * s * (3 - 2 * s)) + FVector(0, 0, LegH * 0.07f * FMath::Sin(PI * s));
					Ft.Fold = (bF ? -40.f : -28.f) * FMath::Sin(PI * s);
					if (s >= 1.f) { Ft.bStepping = false; Ft.bPlanted = true; FVector N; Ft.Plant = Ft.Drawn = I.GroundNear(this, Ft.To, FootPt, &N); Ft.Normal = N; ++Steps; PawSound(l, Ft.Plant, 0.4f); }
				}
				else if (!Ft.bPlanted)
				{
					// a swing caught by the stop finishes onto the rest spot
					if (bNewSteps) StartStep(Ft.Drawn, I.GroundNear(this, RestNow, FootPt), 0.2f, 0.06f);
					else { Ft.From = Ft.Drawn; Ft.To = I.GroundNear(this, RestNow, FootPt); Ft.Swing = 0.f; Ft.bStepping = true; }
				}
				else if (bRhythm && I.Ground(this, Ft.Plant + FVector(0, 0, LegH * 0.9f)).Z > Ft.Plant.Z + 6.f) { Ft.Why = 6; StartStep(Ft.Plant, I.GroundNear(this, RestNow, FootPt), 0.2f, 0.1f); }
				else { Ft.Drawn = Ft.Plant; Ft.Fold = FMath::FInterpTo(Ft.Fold, bF ? 2.f : 3.f, Dt, 8.f); Ft.Roll = FMath::FInterpTo(Ft.Roll, 0.f, Dt, 8.f); }
				continue;
			}
			const float p = Frac(Phase - Offs[l]);
			// an early lift swings until the phase comes round to this leg's footfall again
			if (Ft.bEarly && (!bRhythm || p < Ft.LastP - 0.5f)) Ft.bEarly = false;
			Ft.LastP = p;
			const bool bStance = p < Duty && !Ft.bEarly;
			if (!bNewSteps && Ft.bStepping) { Ft.bStepping = false; Ft.bPlanted = true; FVector N; Ft.Plant = Ft.Drawn = I.GroundNear(this, Ft.To, FootPt, &N); Ft.Normal = N; }
			if (bStance)
			{
				if (!Ft.bPlanted)
				{
					// the swing's time is up: a paw still short of its landing (the footfalls shifted with the gait) finishes the step on an arc
					// the swing's end falls between two frames: a paw short of its landing by no more than about one step of its own swing is
					// put down there (the old 4 cm bar, against a pup's paw moving ~19 cm a frame, sent most footfalls into a catch-up step)
					const float Bar = bRhythm ? FMath::Max(4.f, 1.5f * Ft.SwingStep + 2.f) : 4.f;
					if (bRhythm)
					{
						// the landing is put down inside the leg's reach as it touches (the body ran on or eased off after it was aimed): landed
						// outside, it was stepped again at once (the first fix run: a quarter of a pup's corrective steps)
						const FVector Rb = YawR.UnrotateVector(Ft.To - RestNow);
						const float Ac = FMath::Clamp(Rb.X, I.Win[l].X * 0.9f, I.Win[l].Y * 0.95f);
						if (Ac != Rb.X) Ft.To = I.GroundNear(this, Ft.To + YawR.RotateVector(FVector(Ac - Rb.X, 0.f, 0.f)), FootPt);
					}
					if (bNewSteps && FVector::Dist(Ft.Drawn, Ft.To) > Bar)
					{ StartStep(Ft.Drawn, Ft.To, FMath::Clamp(FVector::Dist(Ft.Drawn, Ft.To) / 400.f, 0.06f, 0.14f), 0.03f); Ft.Why = 5; continue; }
					FVector N; Ft.Plant = I.GroundNear(this, Ft.To, FootPt, &N); Ft.Normal = N; Ft.bPlanted = true; ++Steps; PawSound(l, Ft.Plant, 0.45f + 0.5f * FMath::Clamp(GetVelocity().Size2D() / FMath::Max(1.f, SprintV), 0.f, 1.f));
				}
				// the paw stays; if the body has carried on past what the leg reaches (a sudden sprint, a shove), it steps to catch up (never
				// dragged: an earlier take's planted paws slid at up to 17 m/s)
				const FVector Rel = YawR.UnrotateVector(Ft.Plant - FootPt);
				// out of reach before it shows: behind or ahead of the leg's measured window (with the frame's travel), or the last pose missed it
				// (the old test also took a whole frame's travel off: at a pup's 16 cm a frame against 27 cm of reach it fired on the second frame
				// of every stance)
				const bool bOldStride = WP::Has(TEXT("wpoldstride"));
				const float Along = YawR.UnrotateVector(Ft.Plant - RestNow).X - (bNewSteps && bOldStride ? SmoothSpeed * Dt : 0.f);
				const float WinK = bOldStride ? 0.97f : 1.f;
				const bool bWin = bNewSteps && (Along < I.Win[l].X * WinK || Along > I.Win[l].Y * WinK);
				// a planted paw that something has come down over (the pushed log settling, a pup stepping off the log beside its end: the ground
				// test ignores the log while it moves) is inside it: it steps out (an earlier take and the first fix run: paws 30-47 cm inside the log)
				// (traced from higher than the gait's own ground test: a pup's starts inside the log, 29 cm over its paw)
				const bool bBuried = bRhythm && I.Ground(this, Ft.Plant + FVector(0, 0, LegH * 0.9f)).Z > Ft.Plant.Z + 6.f;
				const bool bOut = bBuried || bWin || Rel.X < I.Rest[l].X - LegH * 1.15f || FVector::Dist2D(Ft.Plant, RestNow) > LegH * 1.45f || (Anim && Anim->ReachMiss[l] > (bRhythm && SmoothSpeed > 150.f ? 5.f : 3.f));
				if (bOut)
				{
					if (bNewSteps)
					{
						Ft.Why = bWin ? 1 : Rel.X < I.Rest[l].X - LegH * 1.15f ? 2 : FVector::Dist2D(Ft.Plant, RestNow) > LegH * 1.45f ? 3 : 4;
						// out of reach once it has borne weight for a while: it lifts now and swings to its next footfall on the stride's clock
						// (a real gallop's stance ends early as the speed rises); right after touchdown a corrective step is still needed
						if (bBuried) Ft.Why = 6;
						if (bRhythm && p >= 0.3f * Duty && !bBuried)
						{
							Ft.Why += 20; Ft.bEarly = true; Ft.RelP = p; Ft.bPlanted = false; Ft.From = Ft.To = Ft.Plant; Ft.SwingStep = 0.f;
							Ft.Drawn = Ft.Plant; continue;
						}
						FVector N; const FVector To = LandIn(0.15f, &N); StartStep(Ft.Plant, To, 0.15f, 0.12f); Ft.Normal = N; continue;
					}
					Ft.bPlanted = false; Ft.From = Ft.Plant;
				}
				Ft.Drawn = Ft.Plant;
				const float sp = p / FMath::Max(Duty, 0.05f);
				Ft.Fold = bF ? FMath::Lerp(3.f, -14.f, Sm(0.25f, 1.f, sp)) : FMath::Lerp(4.f, -26.f, Sm(0.2f, 1.f, sp));
				Ft.Roll = (bF ? 10.f : 22.f) * Sm(0.65f, 1.f, sp);
			}
			else
			{
				// a normal swing runs from the end of the stance to the next footfall; an early lift from where it left (a longer swing)
				const float SwSpan = Ft.bEarly ? FMath::Max(0.05f, 1.f - Ft.RelP) : FMath::Max(1.f - Duty, 0.05f);
				const float s = FMath::Clamp(Ft.bEarly ? (p - Ft.RelP) / SwSpan : (p - Duty) / SwSpan, 0.f, 1.f);
				if (Ft.bPlanted) { Ft.bPlanted = false; Ft.From = Ft.Plant; Ft.To = Ft.Plant; Ft.SwingStep = 0.f; }
				// the landing: where this paw's rest spot will be at touchdown, plus half a stance of travel (so it passes under the hip at
				// mid-stance); re-aimed through the first two thirds of the swing, then held
				const float Left = (1.f - s) * SwSpan / Freq;
				if (s < 0.68f) { FVector N; Ft.To = LandIn(Left, &N); Ft.Normal = N; }
				float e = s * s * s * (s * (s * 6 - 15) + 10);
				const bool bOldSwing = bOld || WP::Has(TEXT("wpoldstride"));
				if (!bOldSwing)
				{
					// the swing leaves the ground already moving forward and comes down a little slower than the body: started from rest in the
					// world (the old curve) a paw at a gallop stayed put for two frames while the body ran on 16 cm a frame, fell out of reach
					// behind and a catch-up step took over (measured: the pups' forelegs were in catch-up steps half the time, out of rhythm)
					const float Tsw = SwSpan / FMath::Max(0.3f, Freq), Dd = FMath::Max(1.f, FVector::Dist2D(Ft.From, Ft.To));
					const float c0 = FMath::Clamp(0.6f * SmoothSpeed * Tsw / Dd, 0.f, 1.2f), c1 = FMath::Clamp(0.55f * SmoothSpeed * Tsw / Dd, 0.f, 1.f);
					const float s2 = s * s, s3 = s2 * s;
					e = (-2.f * s3 + 3.f * s2) + c0 * (s3 - 2.f * s2 + s) + c1 * (s3 - s2);
				}
				FVector P = FMath::Lerp(Ft.From, Ft.To, e);
				if (!bOldSwing)
				{
					// never drawn beyond what the leg reaches along the body (its measured window, with a little room)
					const FVector Rb = YawR.UnrotateVector(P - RestNow);
					const float Ac = FMath::Clamp(Rb.X, I.Win[l].X * 0.97f, I.Win[l].Y * 0.97f);
					if (Ac != Rb.X) P += YawR.RotateVector(FVector(Ac - Rb.X, 0.f, 0.f));
				}
				P.Z = FMath::Lerp(Ft.From.Z, Ft.To.Z, s) + LiftH * FMath::Pow(FMath::Max(0.f, FMath::Sin(PI * s)), 0.8f);
				Ft.SwingStep = FVector::Dist(P, Ft.Drawn);
				Ft.Drawn = P;
				Ft.Fold = bF ? FMath::Lerp(-14.f, 3.f, Sm(0.6f, 1.f, s)) - (GaitW[2] * 95.f + (1 - GaitW[2]) * 75.f) * FMath::Pow(FMath::Max(0.f, FMath::Sin(PI * FMath::Min(1.f, s * 1.15f))), 0.7f)   /* sin(PI) is -8.7e-8 in float: a fractional power of it is NaN (an earlier take's front legs were NaN for 215 frames) */
				             : FMath::Lerp(-26.f, 4.f, Sm(0.55f, 1.f, s)) - 32.f * FMath::Sin(PI * FMath::Min(1.f, s * 1.2f));
				Ft.Roll = FMath::Lerp(22.f, 0.f, Sm(0.f, 0.3f, s));
			}
		}
		// a pup rearing up to box (the wrestle): its forepaws come up in front of the chest and paw at the other, off the ground (an earlier take kept them
		// planted under a reared body: legs stretched down, paws 15-20 cm over the ground)
		if (!bOld && WrestleW > 0.01f)
			for (int32 l = 0; l < 2; ++l)
			{
				FWPFoot& Ft = Foot[l];
				const float Bx = FMath::Sin(ActT * 2.f * PI * 2.2f + l * PI);
				const FVector Box = FootPt + YawR.RotateVector(FVector(ShoulderX + LegH * (0.30f + 0.12f * Bx), I.Rest[l].Y * 1.3f, LegH * (0.62f + 0.10f * Bx)));
				Ft.Drawn = FMath::Lerp(Ft.Drawn, Box, WrestleW);
				Ft.Fold = FMath::Lerp(Ft.Fold, -55.f, WrestleW); Ft.Roll = 0.f;
				if (WrestleW > 0.35f) { Ft.bPlanted = false; Ft.bStepping = false; Ft.To = I.GroundNear(this, RestW(l, FootPt, YawR), FootPt); }
			}
		// standing: pick one drifted paw to settle
		if (!bMoving && !(Foot[0].bStepping || Foot[1].bStepping || Foot[2].bStepping || Foot[3].bStepping))
		{
			int32 Best = -1; float BestD = LegH * 0.12f;
			for (int32 l = 0; l < 4; ++l) { const float D = FVector::Dist2D(Foot[l].Plant, RestW(l, FootPt, YawR)); if (Foot[l].bPlanted && D > BestD) { BestD = D; Best = l; } }
			I.SettleWait -= Dt;
			if (Best >= 0 && I.SettleWait <= 0.f) { FWPFoot& Ft = Foot[Best]; Ft.bStepping = true; Ft.bPlanted = false; Ft.Swing = 0.f; Ft.From = Ft.Plant; Ft.To = I.GroundNear(this, RestW(Best, FootPt, YawR), FootPt); Ft.SwingLen = 0.22f; Ft.Lift = 0.07f; I.SettleWait = 0.12f; }
		}
	}

	// ---- the body over its feet: height and pitch from the ground the paws stand on, roll across it, the gait's bob and rock, the lean
	// into a turn, the spine's gather and stretch at the gallop
	{
		const float Zf = (Foot[0].Drawn.Z + Foot[1].Drawn.Z) * 0.5f, Zh = (Foot[2].Drawn.Z + Foot[3].Drawn.Z) * 0.5f;
		const float Zl = (Foot[0].Drawn.Z + Foot[2].Drawn.Z) * 0.5f, Zr = (Foot[1].Drawn.Z + Foot[3].Drawn.Z) * 0.5f;
		float GP = 0.f, GR = 0.f, Hz = 0.f;
		if (bGrounded)
		{
			// the planted paws' ground (swinging paws are lifted: their ground is their landing)
			float Gf = 0, Gh = 0, Gl = 0, Gr = 0;
			// each paw's ground where it last stood (an earlier take read a swinging paw's re-aimed landing every frame: the back's height, pitch and
			// roll followed its jitter)
			auto PawG = [&](int32 l) { return bOld ? (Foot[l].bPlanted ? Foot[l].Plant.Z : Foot[l].To.Z) : Foot[l].Plant.Z; };
			// the back's pitch and roll follow the ground under the four rest spots, sampled every frame as the body moves (continuous), not the
			// plants: a plant's height steps at each footfall, and on a pup's 27 cm body a 1 cm tuft tipped the back 2 deg about 15 times a
			// second ("his whole back jitters"); the plants still lower the body for a paw in a dip (below)
			const bool bRestG = !bOld && !WP::Has(TEXT("wpoldstride"));
			float RestGz[4];
			for (int32 l = 0; l < 4; ++l) RestGz[l] = bRestG ? I.GroundNear(this, RestW(l, FootPt, YawR), FootPt).Z : PawG(l);
			for (int32 l = 0; l < 4; ++l)
			{
				const float Gz = RestGz[l];
				if (l < 2) Gf += Gz * 0.5f; else Gh += Gz * 0.5f;
				if (l % 2 == 0) Gl += Gz * 0.5f; else Gr += Gz * 0.5f;
			}
			// the pitch puts each pair of legs over its own ground; a paw whose ground lies lower than its pair's (across a slope, a bank's
			// edge) needs the body lowered or its leg cannot reach (measured: paws hung 15-55 cm over the banks)
			float Deficit = 0.f;
			for (int32 l = 0; l < 4; ++l)
			{
				const float Gz = PawG(l);
				Deficit = FMath::Max(Deficit, (l < 2 ? Gf : Gh) - Gz);
			}
			LowerFor = bOld ? 0.f : FMath::Max(0.f, Deficit - LegH * 0.08f);
			GP = FMath::RadiansToDegrees(FMath::Atan2(Gf - Gh, FMath::Max(bRestG ? 50.f : 20.f, BodyLen + LegH * 0.3f)));
			// across the body's real width (the rig's hips are 7 cm apart, a pup's 3: a 3 cm bump tipped the back 7 deg and it flipped at
			// every footfall: "the whole back jitters")
			GR = bOld ? FMath::RadiansToDegrees(FMath::Atan2(Gl - Gr, FMath::Max(10.f, HalfW * 2.f))) * 0.6f
			          : FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Gl - Gr, FMath::Max(HalfW * 2.f, LegH * 0.55f))) * 0.45f, -7.f, 7.f);
			Hz = (Gf + Gh) * 0.5f - FootPt.Z - LowerFor;
		}
		// swimming low: the back at the water line, head and neck out (an earlier take floated her hips 13 cm over the water: she walked on it)
		else if (bSwim) Hz = (WaterZ > -1e5f ? WaterZ : Loc.Z) - LegH * (bOld ? 0.80f : 1.30f) - FootPt.Z;
		WP::Spring(GroundPitch, I.GPV, FMath::Clamp(GP, -28.f, 28.f), 10.f, Dt);
		WP::Spring(GroundRoll, I.GRV, FMath::Clamp(GR, -14.f, 14.f), 10.f, Dt);
		const float Ph = 2 * PI * Phase;
		const float m = FMath::Clamp(SmoothSpeed / FMath::Max(1.f, WalkV * 0.5f), 0.f, 1.f);
		// the walk's and trot's bob and the walk's rock come twice a stride: past ~6 Hz they strobe on a 30 fps film (CLAUDE.md), so they
		// fade out as the stride quickens (a pup's 3.6 Hz stride rocked its back 7 times a second: "the whole back jitters")
		const float H2 = WP::Has(TEXT("wpoldstride")) ? 1.f : Sm(6.5f, 4.2f, 2.f * Freq);
		const float Bob = m * LegH * (H2 * (GaitW[0] * -0.012f * FMath::Cos(2 * Ph) + GaitW[1] * (bOld ? -0.024f : -0.036f) * FMath::Cos(2 * Ph + 0.4f)) + GaitW[2] * 0.055f * FMath::Sin(Ph + 0.5f));
		// the gallop's rock and the spine's gather and stretch, smaller on short legs (a pup's 3.6 Hz stride rocked it 4.5 deg a frame)
		const float Small = bOld ? 1.f : FMath::Clamp(LegH / 60.f, 0.4f, 1.f);
		const float Rock = m * (H2 * GaitW[0] * 1.2f * FMath::Sin(2 * Ph) + GaitW[2] * 6.0f * Small * FMath::Sin(Ph - 0.9f));
		SpinePitch = m * GaitW[2] * 9.f * Small * FMath::Sin(Ph + 1.3f);
		// moving, the body rides a little lower on bent legs (the reach windows are measured for it)
		const float RunLow = bOld ? 0.f : LegH * I.RunDrop * Sm(0.f, 120.f, SmoothSpeed) * (bGrounded ? 1.f : 0.f);
		float WantHz = Hz + Bob - LegH * 0.16f * GatherW - RunLow;
		// the landing's dip (the legs take the weight); the new motion carries it in the body's vertical momentum
		if (bOld) WantHz -= LegH * 0.10f * FMath::Clamp(LandSpeed / 600.f, 0.f, 1.f) * FMath::Exp(-LandT * 9.f) * FMath::Sin(FMath::Min(PI, LandT * 18.f));
		WP::Spring(I.Hz, I.HzV, WantHz, bSwim ? 6.f : (bOld ? 18.f : 11.f), Dt);
		const FVector Mom = YawR.UnrotateVector(MomOff);
		BodyOffset = FVector(Mom.X, Mom.Y, I.Hz + MomOff.Z);
		BodyPitch = GroundPitch + Rock;
		const float WantLean = FMath::Clamp(I.YawRateS * SmoothSpeed / 9000.f * 57.f, -11.f, 11.f) * (GaitW[1] * 0.6f + GaitW[2]);
		WP::Spring(LeanRoll, I.LeanV, WantLean, 6.f, Dt);
		BodyRoll = GroundRoll + LeanRoll;
		WP::Spring(SpineYaw, I.SpineYawV, FMath::Clamp(I.YawRateS * 0.07f, -16.f, 16.f), 8.f, Dt);
		// the tail: drifts out of a turn and lifts on a stop (its own inertia), the rest is Physics Control's
		WP::Spring(I.TailSide, I.TailSideV, FMath::Clamp(-I.YawRateS * 0.05f + 0.f, -25.f, 25.f), 5.f, Dt);
	}
	// the planted paws must not slide (the project rules: a planted foot moving is a fault): measured on the solved pose
	if (Anim)
		for (int32 l = 0; l < 4; ++l)
		{
			if (Foot[l].bPlanted && I.WasPlanted[l]) { const float Sl = FVector::Dist2D(Anim->SolvedPaw[l], I.PrevPaw[l]) / Dt; if (Sl > SlipWorst && Sl < 2000.f) SlipWorst = Sl; }
			I.WasPlanted[l] = Foot[l].bPlanted; I.PrevPaw[l] = Anim->SolvedPaw[l];
		}
}

// ------------------------------------------------------------------------------------------------ the pose layers
void AWPAnimal::StepPose(float Dt)
{
	FWPGaitImpl& I = *Impl;
	auto Ease = [Dt](float& W, float Want, float Rate = 3.5f) { W = FMath::FInterpConstantTo(W, Want, Dt, Rate); };
	ActT += Dt;
	const bool bAirNow = !bGrounded && !bInWater;
	Ease(StalkW, Act == EWPAct::Stalk ? 1.f : 0.f, 3.f);
	Ease(SitW, (Act == EWPAct::Sit || Act == EWPAct::Howl) ? 1.f : 0.f, 2.2f);
	Ease(HowlW, Act == EWPAct::Howl ? 1.f : 0.f, 1.8f);
	Ease(BowW, Act == EWPAct::Bow ? 1.f : 0.f, 3.f);
	Ease(PushW, Act == EWPAct::Push ? 1.f : 0.f, 3.f);
	Ease(TugW, Act == EWPAct::Tug ? 1.f : 0.f, 3.f);
	Ease(SwimW, bInWater ? 1.f : 0.f, 3.f);
	Ease(AirW, bAirNow ? 1.f : 0.f, bAirNow ? 8.f : 5.f);
	Ease(GrazeW, Act == EWPAct::Graze ? 1.f : 0.f, 1.2f);
	Ease(AlertW, Act == EWPAct::Alert ? 1.f : 0.f, 3.f);
	Ease(WrestleW, Act == EWPAct::Wrestle ? 1.f : 0.f, 4.f);
	// face and tail by mood: running ears back, stalking ears forward and tail low, play tail up and wagging, howl ears back
	const float Run = FMath::Clamp((SmoothSpeed - TrotV) / FMath::Max(1.f, LopeV - TrotV), 0.f, 1.f);
	float WantTail = (Kind == EWPKind::Deer || Kind == EWPKind::Stag) ? 0.35f : 0.12f;
	WantTail += 0.35f * Run - 0.45f * StalkW + 0.6f * (BowW + WrestleW) + 0.3f * AlertW - 0.2f * SitW + 0.25f * TugW;
	if (Act == EWPAct::Fall) WantTail = -0.2f;
	Ease(TailUp, WantTail, 2.f);
	Ease(TailWag, (BowW + WrestleW + TugW * 0.6f) > 0.3f ? 1.f : 0.f, 2.f); TailWagT += Dt;
	Ease(EarsBack, FMath::Max3(Run * 0.55f, HowlW * 0.6f, PushW * 0.4f) + (Act == EWPAct::Pounce ? 0.7f : 0.f), 3.f);
	Ease(EarsUp, FMath::Max(StalkW, AlertW), 3.f);
	// panting after running, the howl's open jaw, the stick in the jaws
	I.RunHeat = FMath::Clamp(I.RunHeat + Dt * (Run > 0.3f ? 0.35f : -0.08f), 0.f, 1.f);
	const float PantJaw = I.RunHeat * (0.18f + 0.10f * FMath::Sin(ActT * 2 * PI * 3.2f));
	const float HowlJaw = HowlW * (0.32f + 0.08f * FMath::Sin(ActT * 2 * PI * 0.7f));
	float WantJaw = FMath::Max3(PantJaw, HowlJaw, TugW * 0.22f);
	if (Act == EWPAct::Bite || Act == EWPAct::Pounce) WantJaw = 0.6f;
	Jaw = FMath::FInterpTo(Jaw, WantJaw, Dt, 10.f);
	Breath = FMath::Sin(ActT * 2 * PI * (0.35f + I.RunHeat * 1.2f));

	// ---- feed the pose
	if (!Anim) return;
	FWPQuadIn& Q = Anim->In;
	for (int32 l = 0; l < 4; ++l)
	{
		Q.FootW[l] = Foot[l].Drawn; Q.FootN[l] = Foot[l].bPlanted ? Foot[l].Normal : FVector::UpVector;
		float Fold = Foot[l].Fold;
		if (l >= 2) Fold = FMath::Lerp(Fold, 84.f, SitW);               // sitting: the hind paws flat in front of the hocks
		Q.Fold[l] = Fold; Q.ToeRoll[l] = Foot[l].Roll * (1.f - SitW);
	}
	Q.Reach = bRagdoll ? 0.f : 1.f;
	Q.BodyOff = FVector(BodyOffset.Y * -1.f, BodyOffset.X, BodyOffset.Z);     // actor -> component axes
	Q.Pitch = BodyPitch; Q.Roll = BodyRoll; Q.SpinePitch = SpinePitch; Q.SpineYaw = SpineYaw;
	// the look point glides to a new target (a waypoint, the next stone, a pup: an earlier take snapped the head round at every change) and the look
	// fades for a target behind her (its yaw clamp flipped from one side to the other as it crossed behind)
	if (!LookAt.IsNearlyZero())
	{
		if (I.LookS.IsNearlyZero() || WP::Has(TEXT("wpoldmotion"))) { I.LookS = LookAt; I.LookSV = FVector::ZeroVector; }
		else WP::Spring(I.LookS, I.LookSV, LookAt, 4.5f, Dt);
	}
	float LookBehind = 1.f;
	if (!WP::Has(TEXT("wpoldmotion")) && !I.LookS.IsNearlyZero())
	{
		const float A = FMath::Abs(WP::DeltaDeg(Facing, (I.LookS - GetActorLocation()).Rotation().Yaw));
		LookBehind = Sm(125.f, 85.f, A);
	}
	Q.LookW = WP::Has(TEXT("wpoldmotion")) ? LookAt : I.LookS; Q.LookWt = LookW * LookBehind;
	Q.Jaw = Jaw; Q.EarsBack = EarsBack; Q.EarsUp = EarsUp; Q.TailUp = TailUp; Q.TailWag = TailWag; Q.TailWagT = TailWagT; Q.TailSide = I.TailSide; Q.Breath = Breath;
	Q.SitW = SitW; Q.BowW = BowW; Q.HowlW = HowlW; Q.StalkW = StalkW; Q.PushW = PushW; Q.TugW = TugW; Q.SwimW = SwimW; Q.AirW = AirW; Q.RearW = WrestleW; Q.GrazeW = GrazeW;
	{
		const float AP = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(AirVel.Z, FMath::Max(50.f, AirVel.Size2D()))) * 0.55f, -25.f, 22.f);
		// eased: the leap's velocity drops to nothing the frame it lands, and the pitch with it (measured: hips 13 cm down, head 14 cm up in a frame)
		if (WP::Has(TEXT("wpoldmotion"))) I.AirPitchS = AP; else WP::Spring(I.AirPitchS, I.AirPitchV, AP, 9.f, Dt);
		Q.AirPitch = I.AirPitchS;
	}
	Q.NeckUpBase = (Kind == EWPKind::Deer || Kind == EWPKind::Stag) ? 58.f : 0.f;
	Q.LegH = LegH;
}

FString AWPAnimal::ResultLine() const
{
	return FString::Printf(TEXT("steps=%d slip_worst=%.0f knocks=%d"), Steps, SlipWorst, Knocks);
}

void AWPAnimal::CheckDrawn(float Dt)
{
	// the drawn body against the drawn world, after this frame's pose: every planted paw on the ground under it (a trace onto the statics and
	// the log, as the gait plants them), not sliding, the pelvis without jolts, the drawn yaw without steps. A teleport restarts the history.
	if (!Anim || bRagdoll || Dt <= 0.f || !GetMesh()) return;
	++DrawnFrames; ++SinceTeleport;
	const FVector Pel = BoneW(TEXT("Pelvis"));
	const float MeshYaw = GetMesh()->GetComponentRotation().Yaw + 90.f;
	if (DrawnFrames > 1 && FVector::Dist(Pel, PrevPelvis) > 250.f) { SinceTeleport = 0; }
	const bool bWarm = SinceTeleport > 4;      // the first frames after a spawn or a teleport settle the pose
	PelvisJolt = bWarm ? (Pel - 2.f * PrevPelvis + PrevPelvis2).Size() : 0.f;
	YawStep = bWarm ? FMath::Abs(WP::DeltaDeg(PrevFacing, MeshYaw)) : 0.f;
	PrevPelvis2 = SinceTeleport == 0 ? Pel : PrevPelvis; PrevPelvis = Pel; PrevFacing = MeshYaw;
	const bool bGroundPose = bGrounded && !bInWater && !Move()->IsCustom(EWPMove::Paddle);
	for (int32 l = 0; l < 4; ++l)
	{
		const FVector P = Anim->SolvedPaw[l];
		const bool bPl = bWarm && bGroundPose && Foot[l].bPlanted;
		PawGap[l] = 0.f; PawSlide[l] = 0.f;
		if (bPl)
		{
			const FVector G = Impl->Ground(this, P);
			PawGap[l] = P.Z - G.Z;
			if (PrevPlanted[l]) PawSlide[l] = FVector::Dist2D(P, PrevSolved[l]) / Dt;
		}
		PrevPlanted[l] = bPl; PrevSolved[l] = P;
	}
	float Fl = 0.f, Sk = 0.f, Sl = 0.f;
	for (int32 l = 0; l < 4; ++l) { Fl = FMath::Max(Fl, PawGap[l]); Sk = FMath::Min(Sk, PawGap[l]); Sl = FMath::Max(Sl, PawSlide[l]); }
	if (Fl > 5.f) { ++Drawn.FloatN; Drawn.FloatWorst = FMath::Max(Drawn.FloatWorst, Fl); }
	if (Sk < -5.f) { ++Drawn.SinkN; Drawn.SinkWorst = FMath::Min(Drawn.SinkWorst, Sk); }
	// a planted paw creeping at a walk reads as skating; at a gallop a few cm at a stance's end hide in the speed: the bar follows the body's speed
	if (Sl > FMath::Max(60.f, 0.12f * GetVelocity().Size2D())) { ++Drawn.SlideN; Drawn.SlideWorst = FMath::Max(Drawn.SlideWorst, Sl); }
	if (PelvisJolt > 10.f) { ++Drawn.JoltN; Drawn.JoltWorst = FMath::Max(Drawn.JoltWorst, PelvisJolt); }
	if (YawStep > 15.f) { ++Drawn.YawN; Drawn.YawStepWorst = FMath::Max(Drawn.YawStepWorst, YawStep); }
	// running on its own legs (not a custom mode: the tug backs away on purpose): the drawn body points the way it travels (body_crab: take
	// 3's pups slid up to 77 deg sideways), and its legs step on the stride's beat (off_beat: frames with a leg in a free corrective step)
	const FVector Vh = GetVelocity() * FVector(1, 1, 0);
	if (bWarm && bGroundPose && Move()->MovementMode == MOVE_Walking && Vh.Size() > 150.f)
	{
		++Drawn.RunN;
		const float Crab = FMath::Abs(WP::DeltaDeg(MeshYaw, Vh.Rotation().Yaw));
		if (Crab > 30.f) { ++Drawn.CrabN; Drawn.CrabWorst = FMath::Max(Drawn.CrabWorst, Crab); }
		bool bOff = false; for (int32 l = 0; l < 4; ++l) bOff |= Foot[l].bStepping;
		if (bOff) ++Drawn.OffBeatN;
	}
}

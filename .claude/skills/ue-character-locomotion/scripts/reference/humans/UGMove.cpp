// How the explorer moves and reacts, built with these skills:
//  ue-character-movement:
//   - the engine's CharacterMovementComponent moves him: CalcVelocity with friction and braking, MOVE_Walking with floor detection, step-up
//     and the walkable-angle test on the real collision (the terrain's and the kits' meshes), MOVE_Falling with gravity and air control,
//     ACharacter::Jump with JumpZVelocity; moving bases come for free: the bridge planks and rim slabs are physics bodies he stands on and
//     rides, and his weight presses on them (StandingDownwardForceScale), which is what sags the bridge under him;
//   - two custom modes in PhysCustom (UUGCharMove below): Climb (up the face on its measured holds) and Push (driving the block through the
//     physics engine);
//   - the mantles onto the block and over the terrace's lip are root motion sources: FRootMotionSource_MoveToForce, up, then over the lip;
//   - a knock is a constant-force root motion source along the blow (the skill's knockback example).
//  ue-tool-physics-control:
//   - his upper body is simulated and pulled back to the animation by Physics Control (the firm preset; legs and pelvis kinematic; arms in
//     parent space only), so blows, landings and the bridge's sway move his trunk, head and arms, and he comes back within ~1.5 s;
//   - hits wait until the chest reports it is simulating (the skill's trap: an impulse on a still-kinematic body does nothing).
#include "UGHero.h"
#include "UGCharMove.h"
#include "UGCommon.h"
#include "UGSet.h"
#include "UGGameMode.h"
#include "UGKitData.h"
#include "UGAnim.h"
#include "TwoBoneIK.h"
#include "Core/PBIKBody.h"
#include "Core/PBIKConstraint.h"
#include "Core/PBIKDebug.h"
#include "Core/PBIKSolver.h"
#include "GameFramework/RootMotionSource.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "PhysicsControlComponent.h"
#include "PhysicsControlData.h"
#include "PhysicsControlLimbData.h"
#include "Engine/World.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
	constexpr float Grav = 1350.f, JumpV = 620.f, WalkV = 165.f, RunV = 430.f, SprintV = 560.f;
	FVector BlockHalf() { return FVector(UGPlan::BlockSize * 50.f); }
}

struct FUGMoveImpl
{
	UPhysicsControlComponent* PCC = nullptr;        // kept alive in Hero->BuildExtras
	FName Chest, Head; TArray<FName> SimBones;
	TArray<FName> UpperBM; float PhysBlend = 1.f;    // the trunk's, head's and arms' body modifiers; their physics blend weight now
	float LastSlipT = 9.f, LastBumpT = -1.f, SoftT = 9.f; bool bWasPush = false;
	bool bPendingHit = false; FVector PendingImpulse = FVector::ZeroVector; FName PendingBone;
	// mantle: two root motion sources in turn (up, then over the lip)
	int32 MantleStage = 0; uint16 MantleId = 0; FVector MantleA, MantleB; float MantleLen = 1.f; bool bMantleToBlock = false;
	bool bOnBlock = false, bWasFalling = false, bPushed = false; float PrevVz = 0.f, JumpHold = 0.f;
	float Yaw = 0.f, YawV = 0.f;
};

// ------------------------------------------------------------------------------------------------ UUGCharMove (ue-character-movement)
UUGCharMove::UUGCharMove()
{
	// the game's tuned feel, expressed as the component's own properties
	MaxWalkSpeed = RunV; MaxAcceleration = 1900.f; BrakingDecelerationWalking = 2600.f; GroundFriction = 8.f; BrakingFrictionFactor = 1.f;
	JumpZVelocity = JumpV; GravityScale = Grav / 980.f; AirControl = 0.35f; FallingLateralFriction = 0.2f;
	MaxStepHeight = 45.f; SetWalkableFloorAngle(46.f); PerchRadiusThreshold = 12.f; bCanWalkOffLedges = true;
	bOrientRotationToMovement = true; RotationRate = FRotator(0.f, 540.f, 0.f); bUseControllerDesiredRotation = false;
	bRunPhysicsWithNoController = true;
	MaxSimulationTimeStep = 1.f / 60.f; MaxSimulationIterations = 8;
	// physics interaction: his weight on the planks and slabs he stands on; a light push on loose bodies he walks into
	bEnablePhysicsInteraction = true; Mass = 85.f; StandingDownwardForceScale = 0.55f;
	PushForceFactor = 90000.f; InitialPushForceFactor = 200.f; bPushForceScaledToMass = false; bScalePushForceToVelocity = true;
	// leaving a swinging plank carries its sideways motion, never its vertical kick (that launched him 14 m into the air off the bridge)
	// no base velocity is imparted when he leaves a base: a plank's vertical kick launched him 14 m up, and at the bridge's end a plank whipping
	// on the chain threw him 5 m forward in 0.17 s (measured, hero.csv); on the planks and slabs he still rides the base while he stands on it
	bImpartBaseVelocityX = bImpartBaseVelocityY = bImpartBaseVelocityZ = false;
	MaxCustomMovementSpeed = 120.f;
}

float UUGCharMove::GetMaxSpeed() const
{
	if (IsCustom(EUGCustomMove::Climb)) return ClimbSpeed;
	if (IsCustom(EUGCustomMove::Push)) return PushSpeed;
	return Super::GetMaxSpeed();
}

void UUGCharMove::OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode)
{
	if (IsCustom(EUGCustomMove::Climb) && !(PreviousMovementMode == MOVE_Custom && PreviousCustomMode == (uint8)EUGCustomMove::Climb)) ClimbPhaseS = 0.f;
	if (IsCustom(EUGCustomMove::Push) && !(PreviousMovementMode == MOVE_Custom && PreviousCustomMode == (uint8)EUGCustomMove::Push)) PushPhaseS = 0.f;
	Super::OnMovementModeChanged(PreviousMovementMode, PreviousCustomMode);
	// facing is held to the wall or the block in the custom modes (the template's climbing rule), to the travel otherwise
	bOrientRotationToMovement = !(MovementMode == MOVE_Custom || MovementMode == MOVE_Flying);
	if (!IsCustom(EUGCustomMove::Push)) PushForceN = 0.f;
	// a slimmer capsule on the rock (the drawn body is unchanged): a full-width one snagged under the scanned face's ledges
	if (UCapsuleComponent* Cap = CharacterOwner ? CharacterOwner->GetCapsuleComponent() : nullptr)
	{
		if (StandRadius <= 0.f) StandRadius = Cap->GetUnscaledCapsuleRadius();
		const bool bClimb = IsCustom(EUGCustomMove::Climb);
		Cap->SetCapsuleRadius(bClimb ? StandRadius * 0.6f : StandRadius, true);
		// on the rock the traces place him (a hand's width off its most protruding point); the capsule's sweep against the scanned shell
		// found pockets behind its lips and held him there (measured: stuck at 6.1 m, the blocking face looking east, into the cliff)
		Cap->SetCollisionResponseToChannel(ECC_WorldStatic, bClimb ? ECR_Ignore : ECR_Block);
		if (bClimb) { ClimbBackOff = 0.f; ClimbStallT = 0.f; ClimbLastZ = Cap->GetComponentLocation().Z; }
	}
}

void UUGCharMove::PhysCustom(float DeltaTime, int32 Iterations)
{
	Super::PhysCustom(DeltaTime, Iterations);      // first: it forwards to ACharacter::K2_UpdateCustomMovement (the skill's ordering rule)
	if (DeltaTime < MIN_TICK_TIME) return;
	if (CustomMovementMode == (uint8)EUGCustomMove::Climb) PhysClimb(DeltaTime, Iterations);
	else if (CustomMovementMode == (uint8)EUGCustomMove::Push) PhysPush(DeltaTime, Iterations);
}

void UUGCharMove::PhysClimb(float DeltaTime, int32 Iterations)
{
	// the climb plane: up and sideways along the face; pressing toward the face climbs (the bot pushes into it)
	const FVector WallUp = FVector::VectorPlaneProject(-GetGravityDirection(), ClimbN).GetSafeNormal();
	const FVector WallRight = FVector::CrossProduct(ClimbN, WallUp);
	const FVector Input = GetLastInputVector();
	const float Into = FMath::Max(0.f, FVector::DotProduct(Input, -ClimbN));
	const FVector P = UpdatedComponent->GetComponentLocation();
	const float Zm = (P.Z - UGKit::CapsuleHalf) / 100.f;
	float Up = Into, Side = 0.f;
	// the traverse round the bulge: between its heights he moves sideways to the upper lane, climbing slowly
	const float TravY = (UGPlan::ClimbLaneY + UGPlan::ClimbTraverse.Z) * 100.f;
	if (Zm > UGPlan::ClimbTraverse.X - 0.2f && Zm < UGPlan::ClimbTraverse.Y && FMath::Abs(P.Y - TravY) > 2.f) { Side = 0.9f * FMath::Sign(TravY - P.Y) * FMath::Sign(FVector::DotProduct(FVector(0, 1, 0), WallRight)); Up *= 0.35f; }
	// a hold gave (the plan's loose holds; the drawing sets SlipT): he drops a hand's breadth and hangs a moment while he catches himself
	const float SlipT = CastChecked<AUGHero>(CharacterOwner)->SlipT;
	if (SlipT < 0.12f) { Up = -1.3f; Side = 0.f; } else if (SlipT < 0.42f) { Up = 0.f; Side = 0.f; }
	// the climb's rhythm: a climber moves in pulls, not on an escalator. The body creeps while a foot and the opposite hand reach for their
	// next holds (the first three quarters of each 28 cm of the drawn limb cycle, which runs on the same distance) and drives up as the
	// leg straightens under it; 115 cm/s at the peak of the creep's 0.5 and the drive's 1.7 gives about 0.65 m/s on average
	{
		const float U = FMath::Fmod(ClimbPhaseS / 28.f, 1.f);
		const float Bump = FMath::Exp(-FMath::Square((U - 0.86f) / 0.11f)) + FMath::Exp(-FMath::Square((U + 0.14f) / 0.11f));
		const float Rhythm = 0.5f + 1.2f * Bump;
		Up *= Rhythm; Side *= Rhythm;
	}
	Velocity = (WallUp * Up + WallRight * Side).GetClampedToMaxSize(2.f) * GetMaxSpeed();
	// held off the rock as it is: traces into the face from his knees to above his head (and either side) find its most protruding point
	// ahead, and he keeps his capsule a hand's width from it (the scanned face has ledges and a bulge; a plane would jam him under them)
	{
		float Near = 1e9f; const float R = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
		FCollisionQueryParams Q(SCENE_QUERY_STAT(UGClimbProbe), false, CharacterOwner);
		for (float Dz : { -60.f, -15.f, 30.f, 75.f, 120.f, 160.f })
			for (float Dy : { -22.f, 0.f, 22.f })
			{
				FHitResult H; const FVector A = P + FVector(0, Dy, Dz) + ClimbN * 80.f;
				if (GetWorld()->LineTraceSingleByObjectType(H, A, A - ClimbN * 400.f, FCollisionObjectQueryParams(ECC_WorldStatic), Q))
					Near = FMath::Min(Near, (float)FVector::DotProduct(H.ImpactPoint - P, -ClimbN));
			}
		// his centre 52 cm off the most protruding rock : closer, the chase lens's boom
		// started behind a lip of the face and folded onto his legs
		if (Near < 1e8f) Velocity += -ClimbN * FMath::Clamp((Near - FMath::Max(R + 10.f, 52.f) - ClimbBackOff) * 6.f, -90.f, 90.f);
		// no progress up for a third of a second: stand further off the rock and go round what holds him; ease back in while climbing
		if (Into > 0.3f && P.Z - ClimbLastZ < 1.f && SlipT > 0.6f) ClimbStallT += DeltaTime; else { ClimbStallT = 0.f; ClimbLastZ = P.Z; ClimbBackOff = FMath::Max(0.f, ClimbBackOff - 12.f * DeltaTime); }
		if (ClimbStallT > 0.33f) { ClimbBackOff = FMath::Min(70.f, ClimbBackOff + 18.f); ClimbStallT = 0.f; ClimbLastZ = P.Z; UE_LOG(LogUG, Display, TEXT("UG_CLIMB stalled at (%.0f %.0f %.0f): back off %.0f cm, hit n=(%.2f %.2f %.2f) %s near=%.0f"), P.X, P.Y, P.Z, ClimbBackOff, LastClimbHitN.X, LastClimbHitN.Y, LastClimbHitN.Z, *LastClimbHitC, Near); }
	}
	FHitResult Hit(1.f);
	const FVector Delta = Velocity * DeltaTime;
	const FVector Before = UpdatedComponent->GetComponentLocation();
	SafeMoveUpdatedComponent(Delta, FRotator(0.f, 0.f, 0.f).Quaternion(), true, Hit);
	if (Hit.bBlockingHit) { LastClimbHitN = Hit.Normal; LastClimbHitC = Hit.GetComponent() ? Hit.GetComponent()->GetName() : TEXT("?"); SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, true); }
	ClimbPhaseS += FVector::VectorPlaneProject(UpdatedComponent->GetComponentLocation() - Before, ClimbN).Size();
	if (Zm >= UGPlan::ClimbZ1 - 1.5f) bClimbTopReached = true;
}

void UUGCharMove::HandleImpact(const FHitResult& Hit, float TimeSlice, const FVector& MoveDelta)
{
	Super::HandleImpact(Hit, TimeSlice, MoveDelta);         // the component's own physics interaction pushes the body (PushForceFactor)
	const UPrimitiveComponent* C = Hit.GetComponent();
	if (C && C->IsSimulatingPhysics() && C->ComponentHasTag(TEXT("clutter")) && GetWorld())
	{
		const float T = GetWorld()->GetTimeSeconds();
		if (T - BumpTime > 0.25f) { BumpAt = Hit.ImpactPoint; BumpN = Hit.ImpactNormal; BumpSpeed = Velocity.Size2D(); BumpTime = T; }
	}
}

void UUGCharMove::PhysPush(float DeltaTime, int32 Iterations)
{
	// he walks at the push's pace (CalcVelocity: friction and braking as on the ground) and stays on the deck by the floor test
	CalcVelocity(DeltaTime, GroundFriction, false, BrakingDecelerationWalking);
	Velocity.Z = 0.f;
	UPrimitiveComponent* B = PushBody.Get();
	if (B && B->IsSimulatingPhysics())
	{
		// the block: a force through the physics engine that would bring it to his pace within a quarter second, on top of what its friction
		// on the timber takes; capped at what a person driving with his legs can give (2400 N). Its own friction, mass and the wall do the rest.
		const float M = B->GetMass(); const FVector Vb = B->GetPhysicsLinearVelocity();
		const FVector Dir = FVector(Velocity.X, Velocity.Y, 0.f).GetSafeNormal();
		// the push in drives, one a step (0.45 m pushed: half the push clip's stride cycle, which the anim runs on the same distance): the force
		// swells as the planted leg straightens and eases as the other swings through, so the block moves in surges with his steps
		const float Pu = FMath::Fmod(PushPhaseS / 45.f, 1.f);
		const float Drive = 0.55f + 0.9f * (FMath::Exp(-FMath::Square((Pu - 0.6f) / 0.16f)) + FMath::Exp(-FMath::Square((Pu + 0.4f) / 0.16f)));
		const float WantV = FVector::DotProduct(Velocity, Dir) * Drive;
		const float Need = M * (WantV - FVector::DotProduct(Vb, Dir)) / 0.25f / 100.f + 0.3f * M * 9.81f;     // newtons (the static friction, then the pace)
		PushForceN = WantV > 5.f ? FMath::Clamp(Need, 0.f, 2400.f) : 0.f;
		B->AddImpulse(Dir * PushForceN * 100.f * DeltaTime);         // the force over this sub-step (kg cm/s); the component may sub-step a frame
		// he cannot outrun it: his speed toward it is held a little over its own
		const float Lim = FVector::DotProduct(Vb, Dir) + 25.f;
		if (WantV > Lim) Velocity -= Dir * (WantV - Lim);
		static int32 Ln = 0;
		if (++Ln % 20 == 0) UE_LOG(LogUG, Display, TEXT("UG_PUSH mass=%.0f want=%.0f force=%.0fN block_v=%.1f block_x=%.1f awake=%d hero_x=%.1f"), M, WantV, PushForceN, Vb.X, B->GetComponentLocation().X, B->RigidBodyIsAwake() ? 1 : 0, UpdatedComponent->GetComponentLocation().X);
	}
	FHitResult Hit(1.f);
	const FVector Delta = Velocity * DeltaTime;
	const FVector Before = UpdatedComponent->GetComponentLocation();
	SafeMoveUpdatedComponent(Delta, UpdatedComponent->GetComponentQuat(), true, Hit);
	if (Hit.bBlockingHit) SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, false);
	PushPhaseS += FVector::Dist2D(UpdatedComponent->GetComponentLocation(), Before);
	FFindFloorResult F; FindFloor(UpdatedComponent->GetComponentLocation(), F, false);
	if (F.IsWalkableFloor()) { CurrentFloor = F; AdjustFloorHeight(); SetBaseFromFloor(F); }
	else SetMovementMode(MOVE_Falling);
}

// ------------------------------------------------------------------------------------------------ the hero
AUGHero::AUGHero(const FObjectInitializer& OI) : Super(OI.SetDefaultSubobjectClass<UUGCharMove>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = false;
	GetCapsuleComponent()->InitCapsuleSize(UGKit::CapsuleR, UGKit::CapsuleHalf);
	GetCapsuleComponent()->SetCollisionProfileName(TEXT("Pawn"));
	bUseControllerRotationYaw = bUseControllerRotationPitch = bUseControllerRotationRoll = false;
	JumpMaxHoldTime = 0.f; JumpMaxCount = 1;
	Impl = MakePimpl<FUGMoveImpl>();
}

static UUGCharMove* CM(AUGHero* H) { return Cast<UUGCharMove>(H->GetCharacterMovement()); }

void AUGHero::MoveInit()
{
	UUGCharMove* M = CM(this);
	// input is fed by the game mode's tick (the bot): the movement component moves him after it
	if (AUGGameMode* GM = Cast<AUGGameMode>(GetWorld()->GetAuthGameMode())) M->PrimaryComponentTick.AddPrerequisite(GM, GM->PrimaryActorTick);
	M->SetMovementMode(MOVE_Walking);
	Impl->Yaw = Facing;
	Mode = EUGMode::Walk; bGrounded = true;

	// ---- ue-tool-physics-control: the upper body simulated and pulled to the animation (scripts/physctl_setup.cpp, adapted to this rig)
	USkeletalMeshComponent* SK = GetMesh();
	if (!SK || !SK->GetPhysicsAsset()) { UE_LOG(LogUG, Warning, TEXT("UG_PROBLEM no physics asset on the hero: Physics Control off")); return; }
	SK->SetCollisionProfileName(TEXT("Ragdoll"));
	SK->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	SK->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);              // his capsule never pushes his own bodies
	SK->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);       // the planks, drums and the log reach him through Knock(), not as contacts
	SK->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Ignore);
	SK->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Ignore);       // the hands on the rock are the climb's IK, not contacts
	SK->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	SK->SetGenerateOverlapEvents(false);
	SK->RecreatePhysicsState();
	UPhysicsControlComponent* PCC = NewObject<UPhysicsControlComponent>(this, TEXT("PhysicsControl"));
	PCC->RegisterComponent(); AddInstanceComponent(PCC); BuildExtras.Add(PCC);
	PCC->AddTickPrerequisiteComponent(SK);                                 // targets from this frame's animation
	Impl->PCC = PCC;
	TArray<FPhysicsControlLimbSetupData> Limbs;
	auto Limb = [&Limbs](const TCHAR* Name, const TCHAR* Start, bool bParent) { FPhysicsControlLimbSetupData L; L.LimbName = Name; L.StartBone = Start; L.bIncludeParentBone = bParent; Limbs.Add(L); };
	// the limbs before the spine: each limb takes the bodies below its start bone that an earlier limb has not taken (a lesson from an earlier build)
	Limb(TEXT("ArmLeft"), TEXT("L_Clavicle"), false);
	Limb(TEXT("ArmRight"), TEXT("R_Clavicle"), false);
	Limb(TEXT("Head"), TEXT("Neck"), false);
	Limb(TEXT("LegLeft"), TEXT("L_Thigh"), false);
	Limb(TEXT("LegRight"), TEXT("R_Thigh"), false);
	Limb(TEXT("Spine"), TEXT("Spine"), true);                              // with its parent, the pelvis
	FPhysicsControlData WS; WS.LinearStrength = 4.f; WS.AngularStrength = 4.f;    // the firm preset
	FPhysicsControlData PS; PS.LinearStrength = 0.f; PS.AngularStrength = 12.f;
	FPhysicsControlModifierData BM; BM.MovementType = EPhysicsMovementType::Simulated;
	FPhysicsControlNames AllWS, AllPS, AllBM; TMap<FName, FPhysicsControlNames> LimbWS, LimbPS, LimbBM;
	const bool bOk = PCC->CreateControlsAndBodyModifiersFromLimbBones(AllWS, LimbWS, AllPS, LimbPS, AllBM, LimbBM, SK, Limbs, WS, PS, BM);
	// legs and pelvis stay on the animation (else he skates and sinks)
	for (const TCHAR* Leg : { TEXT("LegLeft"), TEXT("LegRight") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(Leg))) for (const FName& B : N->Names) PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Kinematic);
	for (const FName& B : AllBM.Names) if (B.ToString().Contains(TEXT("Pelvis"))) PCC->SetBodyModifierMovementType(B, EPhysicsMovementType::Kinematic);
	// arms swing in parent space only (no world-space hold), firmer than the trunk so they keep the animation's poses (32: measured on a football build)
	for (const TCHAR* Arm : { TEXT("ArmLeft"), TEXT("ArmRight") })
	{
		if (const FPhysicsControlNames* N = LimbWS.Find(FName(Arm))) for (const FName& C : N->Names) PCC->SetControlEnabled(C, false);
		if (const FPhysicsControlNames* N = LimbPS.Find(FName(Arm))) { FPhysicsControlData A = PS; A.AngularStrength = 32.f; for (const FName& C : N->Names) PCC->SetControlData(C, A); }
	}
	// the trunk's, head's and arms' body modifiers (the climb and the push draw them from the animation while the hands hold on)
	for (const TCHAR* Limb3 : { TEXT("Spine"), TEXT("Head"), TEXT("ArmLeft"), TEXT("ArmRight") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(Limb3))) for (const FName& B : N->Names) if (!B.ToString().Contains(TEXT("Pelvis"))) Impl->UpperBM.AddUnique(B);
	// which bones simulate (the chest takes a hit on any bone that does not)
	const UPhysicsAsset* PA = SK->GetPhysicsAsset();
	for (const TCHAR* Limb2 : { TEXT("Spine"), TEXT("Head"), TEXT("ArmLeft"), TEXT("ArmRight") })
		if (const FPhysicsControlNames* N = LimbBM.Find(FName(Limb2)))
			for (const FName& B : N->Names)
				for (const USkeletalBodySetup* BS : PA->SkeletalBodySetups)
				{
					if (!BS) continue;
					const FString Mn = B.ToString(), Bn = BS->BoneName.ToString();     // a body modifier is named after its bone
					if ((Mn == Bn || Mn.StartsWith(Bn + TEXT("_"))) && !Bn.Contains(TEXT("Pelvis"))) Impl->SimBones.AddUnique(BS->BoneName);
				}
	for (const TCHAR* C : { TEXT("Spine2"), TEXT("Spine1"), TEXT("Spine") }) if (Impl->SimBones.Contains(FName(C))) { Impl->Chest = FName(C); break; }
	Impl->Head = Impl->SimBones.Contains(FName(TEXT("Head"))) ? FName(TEXT("Head")) : Impl->Chest;
	FString Bodies; for (const FName& B : Impl->SimBones) Bodies += B.ToString() + TEXT(" ");
	UE_LOG(LogUG, Display, TEXT("UG_PHYSCTL created=%d worldspace=%d parentspace=%d bodies=%d chest=%s simulated: %s"), bOk ? 1 : 0, AllWS.Names.Num(), AllPS.Names.Num(), AllBM.Names.Num(), *Impl->Chest.ToString(), *Bodies);
}

void AUGHero::MoveStep(float Dt)
{
	FUGMoveImpl& I = *Impl; UUGCharMove* M = CM(this);
	const FVector2D Stick = In.Move.GetClampedToMaxSize(1.f);
	StaggerT += Dt; LandT += Dt;
	auto SetMode = [&](EUGMode N) { if (Mode != N) { Mode = N; ModeT = 0.f; } };
	const FVector C = GetActorLocation(), Feet = C - FVector(0, 0, UGKit::CapsuleHalf);

	// ---- respawn below the gorge
	if (Feet.Z < -2500.f)
	{
		SetActorLocation(UG::P2U(UGPlan::Route[0].P) + FVector(0, 0, UGKit::CapsuleHalf + 2.f)); M->Velocity = FVector::ZeroVector; M->SetMovementMode(MOVE_Walking);
		++Respawns; UE_LOG(LogUG, Warning, TEXT("UG_PROBLEM fell_respawn"));
	}

	// ---- the mantles: root motion sources, up then over (the component flies while they drive it)
	if (I.MantleStage > 0)
	{
		const bool bDone = !M->GetRootMotionSourceByID(I.MantleId).IsValid();
		if (bDone && I.MantleStage == 1)
		{
			TSharedPtr<FRootMotionSource_MoveToForce> R = MakeShared<FRootMotionSource_MoveToForce>();
			R->InstanceName = TEXT("MantleOver"); R->AccumulateMode = ERootMotionAccumulateMode::Override; R->Priority = 900;
			R->StartLocation = GetActorLocation(); R->TargetLocation = I.MantleB + FVector(0, 0, UGKit::CapsuleHalf + 2.f); R->Duration = I.MantleLen * 0.42f;
			R->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::SetVelocity; R->FinishVelocityParams.SetVelocity = FVector::ZeroVector;
			I.MantleId = M->ApplyRootMotionSource(R); I.MantleStage = 2;
		}
		else if (bDone && I.MantleStage == 2)
		{
			I.MantleStage = 0; M->SetMovementMode(MOVE_Walking); GrabW = 0.f;
			if (I.bMantleToBlock) I.bOnBlock = true; else I.bOnBlock = false;
		}
		SetMode(EUGMode::Mantle);
	}
	auto StartMantle = [&](const FVector& To, float Len, bool bToBlock)
	{
		I.MantleA = Feet; I.MantleB = To; I.MantleLen = Len; I.bMantleToBlock = bToBlock;
		M->SetMovementMode(MOVE_Flying); M->Velocity = FVector::ZeroVector;
		TSharedPtr<FRootMotionSource_MoveToForce> R = MakeShared<FRootMotionSource_MoveToForce>();
		R->InstanceName = TEXT("MantleUp"); R->AccumulateMode = ERootMotionAccumulateMode::Override; R->Priority = 900;
		R->StartLocation = C; R->TargetLocation = FVector(C.X + (To.X - Feet.X) * 0.12f, C.Y + (To.Y - Feet.Y) * 0.12f, To.Z + UGKit::CapsuleHalf + 8.f); R->Duration = Len * 0.58f;
		I.MantleId = M->ApplyRootMotionSource(R); I.MantleStage = 1; SetMode(EUGMode::Mantle);
	};

	if (I.MantleStage == 0)
	{
		// ---- speeds from the stick (walk below 0.55, run, sprint)
		const float Top = In.bSprint ? SprintV : RunV;
		M->MaxWalkSpeed = Stick.Size() < 0.55f ? FMath::Max(20.f, WalkV * Stick.Size() / 0.55f) : Top;
		if (!Stick.IsNearlyZero()) AddMovementInput(FVector(Stick.X, Stick.Y, 0.f).GetSafeNormal(), 1.f);
		// ---- the jump: ACharacter::Jump; the component lifts him at JumpZVelocity on its tick
		if (In.bJump && M->IsMovingOnGround() && StaggerT > 0.75f && !M->IsCustom(EUGCustomMove::Push)) { Jump(); I.JumpHold = 0.1f; }
		else if ((I.JumpHold -= Dt) <= 0.f) StopJumping();
		// ---- push: grabbing, at the block's face, pushing east -> the Push custom mode
		UPrimitiveComponent* BlockC = Set ? Cast<UPrimitiveComponent>(Set->Block.Get()) : nullptr;
		if (BlockC)
		{
			// the block as it really is (BlockPos() reports the plan's stop line once the rock has stopped it, for the shared bot)
			const FVector B = BlockC->GetComponentLocation(); const float Face = B.X - BlockHalf().X;
			const bool bAtFace = Feet.X > Face - UGKit::CapsuleR - 35.f && Feet.X < Face && FMath::Abs(Feet.Y - B.Y) < BlockHalf().Y && FMath::Abs(Feet.Z - (B.Z - BlockHalf().Z)) < 40.f;
			const bool bAtWall = B.X >= UGPlan::BlockToX * 100.f - 60.f && BlockC->GetPhysicsLinearVelocity().Size() < 5.f && I.bPushed;
			if (M->IsCustom(EUGCustomMove::Push)) I.bPushed = true;
			if (M->MovementMode == MOVE_Walking && In.bGrab && bAtFace && Stick.X > 0.4f && !bAtWall) { M->PushBody = BlockC; M->SetMovementMode(MOVE_Custom, (uint8)EUGCustomMove::Push); }
			if (M->IsCustom(EUGCustomMove::Push) && (!In.bGrab || bAtWall)) M->SetMovementMode(MOVE_Walking);
			// onto the block once it stands at the wall: a mantle
			if (M->MovementMode == MOVE_Walking && !I.bOnBlock && bAtWall && Stick.X > 0.5f && Feet.X > Face - UGKit::CapsuleR - 14.f && FMath::Abs(Feet.Y - B.Y) < 45.f && Feet.Z < B.Z)
				StartMantle(FVector(Face + 32.f, B.Y, B.Z + BlockHalf().Z), 0.95f, true);
		}
		// ---- the climb: on the block's top, walking into the face
		if (I.MantleStage == 0 && I.bOnBlock && M->MovementMode == MOVE_Walking && Stick.X > 0.5f && Feet.X > UGPlan::ClimbX * 100.f - 95.f)
		{ M->ClimbN = FVector(-1, 0, 0); M->bClimbTopReached = false; M->SetMovementMode(MOVE_Custom, (uint8)EUGCustomMove::Climb); I.bOnBlock = false; }
		if (M->IsCustom(EUGCustomMove::Climb) && M->bClimbTopReached)
			StartMantle(FVector(UGPlan::ClimbX * 100.f + 70.f, Feet.Y, UGPlan::ClimbZ1 * 100.f), 1.25f, false);
	}

	// ---- the state the anim, the camera and the bot read
	const FVector V = M->Velocity;
	if (V.Z > 900.f && I.MantleStage == 0)
	{
		const UObject* BaseO = M->GetMovementBaseObject();
		UE_LOG(LogUG, Warning, TEXT("UG_PROBLEM launch vz=%.0f at (%.0f %.0f %.0f) mode=%d base=%s"), V.Z, C.X, C.Y, C.Z, (int32)M->MovementMode, BaseO ? *BaseO->GetName() : TEXT("none"));
	}
	const bool bFalling = M->MovementMode == MOVE_Falling;
	if (I.MantleStage == 0)
	{
		if (M->IsCustom(EUGCustomMove::Climb)) { SetMode(EUGMode::Climb); WallN = M->ClimbN; ClimbW = FMath::Min(1.f, ClimbW + Dt / 0.25f); GrabW = 1.f; }
		else if (M->IsCustom(EUGCustomMove::Push)) { SetMode(EUGMode::Push); PushW = FMath::Min(1.f, PushW + Dt / 0.25f); GrabW = 1.f; }
		else if (bFalling) { if (Mode != EUGMode::Air) AirT = 0.f; SetMode(EUGMode::Air); AirT += Dt; }
		else if (StaggerT < 0.75f) SetMode(EUGMode::Stagger);
		else SetMode(Stick.Size() < 0.05f && V.Size2D() < 10.f ? EUGMode::Idle : EUGMode::Walk);
	}
	if (I.bWasFalling && M->IsMovingOnGround()) { LandT = 0.f; LandSpeed = -I.PrevVz; }
	I.bWasFalling = bFalling; I.PrevVz = V.Z;
	bGrounded = M->IsMovingOnGround();
	if (Mode != EUGMode::Climb) ClimbW = FMath::Max(0.f, ClimbW - Dt / 0.3f);
	if (Mode != EUGMode::Push) PushW = FMath::Max(0.f, PushW - Dt / 0.3f);
	if (Mode != EUGMode::Push && Mode != EUGMode::Climb && Mode != EUGMode::Mantle) GrabW = FMath::Max(0.f, GrabW - Dt / 0.3f);
	// facing: the component turns him to his travel; in the custom modes and the mantles he faces the wall (east), eased
	if (Mode == EUGMode::Climb || Mode == EUGMode::Push || Mode == EUGMode::Mantle)
	{
		UG::SpringDeg(I.Yaw, I.YawV, 0.f, 11.f, Dt); SetActorRotation(FRotator(0.f, I.Yaw, 0.f));
	}
	else { I.Yaw = GetActorRotation().Yaw; I.YawV = 0.f; }
	Facing = GetActorRotation().Yaw;
	DrawnVel = V;

	// ---- Physics Control (the skill's body modifiers): while his hands hold the rock or the block, the trunk and arms are drawn from the
	// animation (blend weight 0), so the climb's and the push's IK put the hands on them; simulated, gravity hung the raised arms below the
	// holds. As he lets go the simulation blends back in over a third of a second, so the knocks and landings after it still land on a body.
	// When a hold gives under him (SlipT) the body is handed to the simulation at once and takes a jolt down the slipping limb (or the
	// chest for a foot), then is drawn back onto the animation over most of a second while he catches himself.
	{
		const bool bSlip = SlipT < 0.05f && I.LastSlipT > 0.05f;
		I.LastSlipT = SlipT; I.SoftT += Dt;
		float WantBlend = 1.f - FMath::Max3(ClimbW, PushW, Mode == EUGMode::Mantle ? 1.f : 0.f);
		// setting his shoulder to the block: the trunk meets it (handed to the simulation, a jolt forward on the chest), then is drawn back onto
		// the push's lean while his hands find the face
		const bool bPushStart = Mode == EUGMode::Push && !I.bWasPush; I.bWasPush = Mode == EUGMode::Push;
		if (bPushStart && I.PCC && I.UpperBM.Num() && !I.Chest.IsNone())
		{
			I.PhysBlend = 0.55f; I.PCC->SetBodyModifiersPhysicsBlendWeight(I.UpperBM, I.PhysBlend); I.SoftT = 0.f;
			I.PendingBone = I.Chest; I.PendingImpulse = GetActorForwardVector() * 140.f * GetMesh()->GetBoneMass(I.Chest); I.bPendingHit = true;
		}
		if (bSlip && I.PCC && I.UpperBM.Num())
		{
			I.PhysBlend = 0.75f; I.PCC->SetBodyModifiersPhysicsBlendWeight(I.UpperBM, I.PhysBlend);
			const FName Bone = SlipLimb == 0 ? FName(TEXT("L_Forearm")) : SlipLimb == 1 ? FName(TEXT("R_Forearm")) : I.Chest;
			if (!Bone.IsNone()) { I.PendingBone = Bone; I.PendingImpulse = FVector(0, 0, -420.f) * GetMesh()->GetBoneMass(Bone) + WallN * 120.f * GetMesh()->GetBoneMass(Bone); I.bPendingHit = true; }
		}
		if (bSlip) I.SoftT = 0.f;
		const float Rate = I.SoftT < 0.9f ? 0.9f : 3.f;
		const float NewBlend = FMath::FInterpConstantTo(I.PhysBlend, WantBlend, Dt, Rate);
		if (I.PCC && I.UpperBM.Num() && FMath::Abs(NewBlend - I.PhysBlend) > 1e-3f) { I.PhysBlend = NewBlend; I.PCC->SetBodyModifiersPhysicsBlendWeight(I.UpperBM, I.PhysBlend); }
	}
	// ---- a shove into the terrace's clutter (the movement component's impact): the shoulder on that side takes it, the trunk twists off the
	// animation and comes back (the firm preset's recovery)
	if (M->BumpTime > I.LastBumpT && I.PCC && !I.Chest.IsNone())
	{
		I.LastBumpT = M->BumpTime;
		const FVector Rt = GetActorRightVector();
		const FName Sh = FVector::DotProduct(M->BumpAt - GetActorLocation(), Rt) > 0.f ? FName(TEXT("R_UpperArm")) : FName(TEXT("L_UpperArm"));
		const FName Bone = I.SimBones.Contains(Sh) ? Sh : I.Chest;
		I.PendingBone = Bone; I.PendingImpulse = M->BumpN.GetSafeNormal2D() * FMath::Clamp(M->BumpSpeed * 0.45f, 80.f, 260.f) * GetMesh()->GetBoneMass(Bone); I.bPendingHit = true;
		UE_LOG(LogUG, Display, TEXT("UG_BUMP %s speed=%.0f at (%.0f %.0f %.0f)"), *Bone.ToString(), M->BumpSpeed, M->BumpAt.X, M->BumpAt.Y, M->BumpAt.Z);
	}
	// ---- Physics Control: queued hits, landings and the deck's jolts reach the simulated upper body
	if (I.PCC && !I.Chest.IsNone() && GetMesh()->IsSimulatingPhysics(I.Chest))
	{
		if (I.bPendingHit) { GetMesh()->AddImpulse(I.PendingImpulse, I.PendingBone.IsNone() ? I.Chest : I.PendingBone, false); I.bPendingHit = false; }
		if (LandT == 0.f && LandSpeed > 250.f) GetMesh()->AddImpulse(FVector(0, 0, -FMath::Clamp(LandSpeed - 250.f, 0.f, 600.f) * 0.9f), I.Chest, true);
	}
	UpdateLimbs(Dt);
}

void AUGHero::KnockImpl(const FVector& Impulse, const FVector& Where)
{
	// the skill's knockback: a constant-force root motion source along the blow; the stagger clip plays; the upper body takes the impulse
	StaggerT = 0.f; StaggerDir = Impulse.GetSafeNormal2D();
	UUGCharMove* M = CM(this);
	TSharedPtr<FRootMotionSource_ConstantForce> K = MakeShared<FRootMotionSource_ConstantForce>();
	K->InstanceName = TEXT("Knockback"); K->Duration = 0.32f; K->AccumulateMode = ERootMotionAccumulateMode::Override; K->Priority = 5;
	K->Force = StaggerDir * FMath::Clamp(Impulse.Size() / 90.f, 150.f, 420.f);
	K->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::ClampVelocity; K->FinishVelocityParams.ClampVelocity = 150.f;
	if (M && (M->MovementMode == MOVE_Walking || M->MovementMode == MOVE_Falling || M->IsCustom(EUGCustomMove::Push)))
	{
		if (M->IsCustom(EUGCustomMove::Push)) M->SetMovementMode(MOVE_Walking);
		M->ApplyRootMotionSource(K);
	}
	// the hit on the nearest simulated bone, as a change of velocity scaled to the blow (queued until the chest simulates)
	FUGMoveImpl& I = *Impl;
	FName Best = I.Chest; float BestD = 1e18f;
	for (const FName& B : I.SimBones) { const float D = FVector::DistSquared(GetMesh()->GetBoneLocation(B), Where); if (D < BestD) { BestD = D; Best = B; } }
	I.PendingImpulse = StaggerDir * FMath::Clamp(Impulse.Size() / 60.f, 200.f, 650.f) * GetMesh()->GetBoneMass(Best) + FVector(0, 0, 60.f) * GetMesh()->GetBoneMass(Best);
	I.PendingBone = Best; I.bPendingHit = true;
}

// ---- the whole-body solve: Full Body IK (ue-game-tools' "Control Rig + Full Body IK" upgrade: "an arm reaches ... the shoulder and spine
// should share the reach"). The PBIK solver of the engine's FullBodyIK plugin, run
// on the trunk and limbs from the pose the clips give (a climber's frog, arms up; the push's lean): hands and feet go onto the rock and the
// block while the spine bends and the clavicles lift to share each reach, from the pelvis where the climb draws it (pinned). Limbs with no
// goal hold where the clip has them (the feet while pushing).
struct FUGBodySolver
{
	FPBIKSolver S; TArray<FCompactPoseBoneIndex> Bones; int32 Eff[4] = { -1, -1, -1, -1 }; int32 EffBone[4] = { -1, -1, -1, -1 }; bool bInit = false, bFail = false;
};

bool UGWholeBodySolve(FUGBodySolver*& St, FCSPose<FCompactPose>& CS, const FUGLimbGoals& G)
{
	const float Wsum = G.HandW[0] + G.HandW[1] + G.FootW[0] + G.FootW[1];
	if (Wsum < 0.01f || UG::ArgF(TEXT("ugnofbik"), 0.f) > 0.5f) return false;
	if (!St) St = new FUGBodySolver();
	FUGBodySolver& B = *St;
	if (B.bFail) return false;
	const FBoneContainer& BC = CS.GetPose().GetBoneContainer();
	if (!B.bInit)
	{
		static const TCHAR* Names[] = { TEXT("Pelvis"), TEXT("Spine"), TEXT("Spine1"), TEXT("Spine2"), TEXT("Neck"), TEXT("Head"),
			TEXT("L_Clavicle"), TEXT("L_UpperArm"), TEXT("L_Forearm"), TEXT("L_Hand"), TEXT("R_Clavicle"), TEXT("R_UpperArm"), TEXT("R_Forearm"), TEXT("R_Hand"),
			TEXT("L_Thigh"), TEXT("L_Calf"), TEXT("L_Foot"), TEXT("R_Thigh"), TEXT("R_Calf"), TEXT("R_Foot") };
		const FReferenceSkeleton& RS = BC.GetReferenceSkeleton();
		TArray<int32> Mesh;
		for (const TCHAR* N : Names) { const int32 Mi = RS.FindBoneIndex(FName(N)); if (Mi == INDEX_NONE) { B.bFail = true; UE_LOG(LogUG, Warning, TEXT("UG_PROBLEM fbik no bone %s"), N); return false; } Mesh.Add(Mi); B.Bones.Add(BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mi))); }
		// the reference pose in component space (the solver's rest lengths)
		FCompactPose Ref; Ref.SetBoneContainer(&BC); Ref.ResetToRefPose();
		FCSPose<FCompactPose> CR; CR.InitPose(Ref);
		for (int32 i = 0; i < Mesh.Num(); ++i)
		{
			int32 Par = -1, M = RS.GetParentIndex(Mesh[i]);
			while (M != INDEX_NONE && Par < 0) { Par = Mesh.IndexOfByKey(M); if (Par == INDEX_NONE) Par = -1; M = RS.GetParentIndex(M); }
			const FTransform T = CR.GetComponentSpaceTransform(B.Bones[i]);
			B.S.AddBone(FName(Names[i]), Par, T.GetLocation(), T.GetRotation(), i == 0);
		}
		const TCHAR* Ends[4] = { TEXT("L_Hand"), TEXT("R_Hand"), TEXT("L_Foot"), TEXT("R_Foot") };
		for (int32 e = 0; e < 4; ++e) { B.Eff[e] = B.S.AddEffector(FName(Ends[e])); B.EffBone[e] = Mesh.IndexOfByKey(RS.FindBoneIndex(FName(Ends[e]))); }
		if (!B.S.Initialize()) { B.bFail = true; UE_LOG(LogUG, Warning, TEXT("UG_PROBLEM fbik init failed")); return false; }
		B.bInit = true;
		UE_LOG(LogUG, Display, TEXT("UG_FBIK ready bones=%d effectors=4"), B.S.GetNumBones());
	}
	// the legs first, each a two-bone reach onto its foothold with the knee bent out and up the way the game asks (a climber's frog): the
	// position-based solve straightens a leg rather than folding it high, so it is given the folded leg and holds the feet where they are
	for (int32 s = 0; s < 2; ++s)
	{
		if (G.FootW[s] < 0.01f) continue;
		const FCompactPoseBoneIndex Th = B.Bones[s == 0 ? 14 : 17], Ca = B.Bones[s == 0 ? 15 : 18], Fo = B.Bones[s == 0 ? 16 : 19];
		FTransform A = CS.GetComponentSpaceTransform(Th), J = CS.GetComponentSpaceTransform(Ca), E = CS.GetComponentSpaceTransform(Fo);
		const FQuat EndRot = E.GetRotation();
		AnimationCore::SolveTwoBoneIK(A, J, E, J.GetLocation() + G.KneeDir[s] * 40.f, FMath::Lerp(E.GetLocation(), G.Foot[s], FMath::Clamp(G.FootW[s], 0.f, 1.f)), false, 1.f, 1.f);
		E.SetRotation(EndRot);
		TArray<FBoneTransform> One; One.Add(FBoneTransform(Th, A)); One.Add(FBoneTransform(Ca, J)); One.Add(FBoneTransform(Fo, E));
		One.Sort(FCompareBoneTransformIndex()); CS.SafeSetCSBoneTransforms(One);
	}
	for (int32 i = 0; i < B.Bones.Num(); ++i) B.S.SetBoneTransform(i, CS.GetComponentSpaceTransform(B.Bones[i]));
	// the trunk resists bending a little (a climber's core), the clavicles give
	for (int32 i = 1; i <= 3; ++i) if (PBIK::FBoneSettings* Bs = B.S.GetBoneSettings(i)) Bs->RotationStiffness = 0.35f;
	for (int32 i : { 4, 5 }) if (PBIK::FBoneSettings* Bs = B.S.GetBoneSettings(i)) Bs->RotationStiffness = 0.6f;
	const FVector Goal[4] = { G.Hand[0], G.Hand[1], G.Foot[0], G.Foot[1] }; const float W[4] = { G.HandW[0], G.HandW[1], G.FootW[0], G.FootW[1] };
	for (int32 e = 0; e < 4; ++e)
	{
		const FTransform Cur = CS.GetComponentSpaceTransform(B.Bones[B.EffBone[e]]);
		PBIK::FEffectorSettings Es; Es.PositionAlpha = 1.f; Es.RotationAlpha = 1.f; Es.StrengthAlpha = 1.f; Es.PullChainAlpha = 1.f; Es.PinRotation = 1.f;
		const FVector At = e >= 2 ? Cur.GetLocation() : FMath::Lerp(Cur.GetLocation(), Goal[e], FMath::Clamp(W[e], 0.f, 1.f));    // feet: held where the legs put them
		B.S.SetEffectorGoal(B.Eff[e], At, Cur.GetRotation(), Es);
	}
	FPBIKSolverSettings Ss; Ss.Iterations = 24; Ss.RootBehavior = EPBIKRootBehavior::PinToInput; Ss.bAllowStretch = false; Ss.MassMultiplier = 1.f;
	B.S.Solve(Ss);
	TArray<FBoneTransform> Out;
	for (int32 i = 1; i < B.Bones.Num(); ++i) { FTransform T; B.S.GetBoneGlobalTransform(i, T); Out.Add(FBoneTransform(B.Bones[i], T)); }
	Out.Sort(FCompareBoneTransformIndex()); CS.SafeSetCSBoneTransforms(Out);
	return true;
}
void UGWholeBodyFree(FUGBodySolver* State) { delete State; }

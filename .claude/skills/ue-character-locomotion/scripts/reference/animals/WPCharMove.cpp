// The animals' movement component (ue-character-movement): see WPCharMove.h. Every change with its skill line is in the build skill log.
#include "WPCharMove.h"
#include "WPCommon.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "Engine/World.h"

UWPCharMove::UWPCharMove()
{
	// the skill's Key Properties, tuned for a 35 kg wolf: quick to start, heavy to stop at a gallop, turns smoothly at speed
	MaxWalkSpeed = 600.f; MaxAcceleration = 1600.f; BrakingDecelerationWalking = 1500.f; GroundFriction = 7.f; BrakingFrictionFactor = 0.8f;
	JumpZVelocity = 420.f; GravityScale = 1.f; AirControl = 0.25f; FallingLateralFriction = 0.1f;
	MaxStepHeight = 32.f; SetWalkableFloorAngle(48.f); PerchRadiusThreshold = 6.f; bCanWalkOffLedges = true; bMaintainHorizontalGroundVelocity = true;
	bOrientRotationToMovement = true; RotationRate = FRotator(0.f, 300.f, 0.f); bUseControllerDesiredRotation = false;
	bRunPhysicsWithNoController = true;
	MaxSimulationTimeStep = 1.f / 60.f; MaxSimulationIterations = 8;
	// stalking: crouched, a lower capsule (ACharacter::Crouch)
	GetNavAgentPropertiesRef().bCanCrouch = true; MaxWalkSpeedCrouched = 120.f; bCanWalkOffLedgesWhenCrouching = true;
	// swimming in the pool's water volume: she floats with her back at the surface and paddles
	MaxSwimSpeed = 170.f; Buoyancy = 1.06f; BrakingDecelerationSwimming = 300.f; OutofWaterZ = 380.f;
	GetNavAgentPropertiesRef().bCanSwim = false;      // the engine never switches to MOVE_Swimming by itself (the pool is no volume): the paddle mode is the swim
	// physics interaction: her weight on the log the pups cross; a shove on loose bodies she walks into (stones, the stick)
	bEnablePhysicsInteraction = true; Mass = 35.f; StandingDownwardForceScale = 0.5f;
	PushForceFactor = 25000.f; InitialPushForceFactor = 120.f; bPushForceScaledToMass = false; bScalePushForceToVelocity = true;
	bPushForceUsingZOffset = true; PushForcePointZOffsetFactor = -0.5f;
	bImpartBaseVelocityX = bImpartBaseVelocityY = false; bImpartBaseVelocityZ = false;   // stepping off a moving log does not throw her
	MaxCustomMovementSpeed = 120.f;
}

float UWPCharMove::GetMaxSpeed() const
{
	if (IsCustom(EWPMove::Push)) return 85.f;
	if (IsCustom(EWPMove::Tug)) return 60.f;
	if (IsCustom(EWPMove::Hold)) return 30.f;
	if (IsCustom(EWPMove::Beam)) return BeamSpeed;
	if (IsCustom(EWPMove::Paddle)) return MaxSwimSpeed;
	if (MovementMode == MOVE_Walking || MovementMode == MOVE_NavWalking) return IsCrouching() ? FMath::Min(MaxWalkSpeedCrouched, GaitCap) : GaitCap;
	return Super::GetMaxSpeed();
}

float UWPCharMove::GetMaxAcceleration() const
{
	// a gallop is reached over a few strides; a stalk eases off and on
	if (IsCrouching()) return 700.f;
	return Super::GetMaxAcceleration() * (GaitCap > 800.f ? 1.25f : 1.f);
}

void UWPCharMove::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
	// an earlier take's pups travelled up to 40 deg off their capsule's facing, and their drawn bodies up to 77 deg (sideways, even backwards: "the
	// body drifting"): friction steering swung the velocity round in a few steps while the capsule turned at its RotationRate. The skill's
	// way is to shape the acceleration and let CalcVelocity do friction, braking and the speed clamp (never write Velocity directly)
	SteerCrab = 0.f;
	const float KeepAnalog = AnalogInputModifier;          // set once per tick, read by every sub-step: changed for this call only
	if (bQuadSteer && MovementMode == MOVE_Walking && !bFluid && UpdatedComponent && !WP::Has(TEXT("wpoldsteer")))
	{
		const FVector Fwd = UpdatedComponent->GetForwardVector().GetSafeNormal2D();
		const FVector A2(Acceleration.X, Acceleration.Y, 0.f); const float Amag = A2.Size();
		if (Amag > KINDA_SMALL_NUMBER && !Fwd.IsNearlyZero())
		{
			const FVector Want = A2 / Amag;
			const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Fwd, Want), -1.f, 1.f)));
			SteerCrab = Ang;
			// the lead allowed: wide while slow (turning on the spot, the legs step round), narrow at a run
			const float Lead = FMath::Lerp(SteerLeadSlow, SteerLeadFast, FMath::Clamp(Velocity.Size2D() / 300.f, 0.f, 1.f));
			if (Ang > Lead)
			{
				const float Sgn = FVector::CrossProduct(Fwd, Want).Z >= 0.f ? 1.f : -1.f;
				Acceleration = Fwd.RotateAngleAxis(Lead * Sgn, FVector::UpVector) * Amag;
				// a turn back on itself is taken slower (a body turns tighter the slower it runs): up to half the speed for a full reversal
				AnalogInputModifier = KeepAnalog * FMath::Lerp(1.f, 0.5f, FMath::Clamp((Ang - 70.f) / 110.f, 0.f, 1.f));
			}
		}
	}
	Super::CalcVelocity(DeltaTime, Friction, bFluid, BrakingDeceleration);
	AnalogInputModifier = KeepAnalog;
}

void UWPCharMove::OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode)
{
	if (IsCustom(EWPMove::Push) && !(PreviousMovementMode == MOVE_Custom && PreviousCustomMode == (uint8)EWPMove::Push)) { PushPhase = 0.f; PushLogV = 0.f; }
	Super::OnMovementModeChanged(PreviousMovementMode, PreviousCustomMode);
	// the facing is held to what she works on in the custom modes, to the travel otherwise (never both: the skill's rule)
	bOrientRotationToMovement = !(IsCustom(EWPMove::Push) || IsCustom(EWPMove::Tug) || IsCustom(EWPMove::Hold) || IsCustom(EWPMove::Beam));
	if (!IsCustom(EWPMove::Push)) ForceN = 0.f;
}

void UWPCharMove::PhysCustom(float DeltaTime, int32 Iterations)
{
	Super::PhysCustom(DeltaTime, Iterations);      // first: it forwards to ACharacter::K2_UpdateCustomMovement (the skill's ordering rule)
	if (DeltaTime < MIN_TICK_TIME) return;
	if (CustomMovementMode == (uint8)EWPMove::Push) PhysPush(DeltaTime);
	else if (CustomMovementMode == (uint8)EWPMove::Tug) PhysTug(DeltaTime);
	else if (CustomMovementMode == (uint8)EWPMove::Hold) PhysHold(DeltaTime);
	else if (CustomMovementMode == (uint8)EWPMove::Beam) PhysBeam(DeltaTime);
	else if (CustomMovementMode == (uint8)EWPMove::Paddle) PhysPaddle(DeltaTime);
}

void UWPCharMove::KeepFloor()
{
	FFindFloorResult F; FindFloor(UpdatedComponent->GetComponentLocation(), F, false);
	if (F.IsWalkableFloor()) { CurrentFloor = F; AdjustFloorHeight(); SetBaseFromFloor(F); }
	else SetMovementMode(MOVE_Falling);
}

void UWPCharMove::MoveAndSlide(const FVector& Delta)
{
	FHitResult Hit(1.f);
	SafeMoveUpdatedComponent(Delta, UpdatedComponent->GetComponentQuat(), true, Hit);
	if (Hit.bBlockingHit) SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, false);
}

void UWPCharMove::HandleImpact(const FHitResult& Hit, float TimeSlice, const FVector& MoveDelta)
{
	Super::HandleImpact(Hit, TimeSlice, MoveDelta);           // the component's own physics interaction pushes the body (PushForceFactor)
	const UPrimitiveComponent* C = Hit.GetComponent();
	static int32 NLog = 0;
	if (WP::Has(TEXT("wphitlog")) && NLog < 40 && CharacterOwner && CharacterOwner->GetName().Contains(TEXT("Wolf")))
	{
		++NLog;
		UE_LOG(LogWP, Display, TEXT("WP_HIT mode=%d comp=%s owner=%s n=(%.2f %.2f %.2f) t=%.2f pen=%d d=%.1f delta=(%.1f %.1f %.1f)"), (int32)MovementMode, C ? *C->GetName() : TEXT("-"),
			Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("-"), Hit.Normal.X, Hit.Normal.Y, Hit.Normal.Z, Hit.Time, Hit.bStartPenetrating ? 1 : 0, Hit.PenetrationDepth, MoveDelta.X, MoveDelta.Y, MoveDelta.Z);
	}
	if (C && C->IsSimulatingPhysics() && C != Body.Get() && GetWorld())
	{
		const float T = GetWorld()->GetTimeSeconds();
		if (T - BumpTime > 0.35f && Velocity.Size2D() > 80.f) { BumpAt = Hit.ImpactPoint; BumpN = Hit.ImpactNormal; BumpSpeed = Velocity.Size2D(); BumpTime = T; }
	}
}

void UWPCharMove::PhysPush(float DeltaTime)
{
	// she walks at the push's pace along its line (CalcVelocity: friction and braking as on the ground): her shoulder stays on the log's end
	UPrimitiveComponent* B = Body.Get();
	Acceleration = PushDir * FMath::Max(0.f, FVector::DotProduct(Acceleration.GetSafeNormal(), PushDir)) * GetMaxAcceleration();
	CalcVelocity(DeltaTime, GroundFriction, false, BrakingDecelerationWalking);
	Velocity.Z = 0.f;
	if (B && B->IsSimulatingPhysics())
	{
		// a force through the physics engine that would bring the log to her pace within a third of a second, on top of what its friction
		// takes; capped at what a 35 kg wolf driving with her hind legs gives. Each stride's drive swells as the planted hind legs straighten.
		B->WakeRigidBody();
		const float M = B->GetMass(); const FVector Vb = B->GetPhysicsLinearVelocity();
		const float Pu = FMath::Fmod(PushPhase / 38.f, 1.f);
		// a steady drive (an earlier take pulsed it with her strides: she and the log surged 0.5-0.8 m/s in turn, a stop-go push)
		const bool bOldP = WP::Has(TEXT("wpoldmotion"));
		const float Drive = bOldP ? 0.55f + 0.9f * (FMath::Exp(-FMath::Square((Pu - 0.55f) / 0.18f)) + FMath::Exp(-FMath::Square((Pu + 0.45f) / 0.18f))) : 1.f;
		// the pace she drives at (not her speed this step: held to the log's speed below, that would only ever creep)
		const float WantV = PushPace * FMath::Clamp(Acceleration.Size() / FMath::Max(1.f, GetMaxAcceleration()), 0.f, 1.f) * Drive;
		const float Mu = 0.38f;
		const float Need = M * (WantV - FVector::DotProduct(Vb, PushDir)) / 0.33f / 100.f + Mu * M * 9.81f;
		ForceN = WantV > 4.f ? FMath::Clamp(Need, 0.f, PushMaxN) : 0.f;
		// at the log's end, low on it (her chest and shoulder): it slides along its axis rather than rolling off it
		const FVector End = B->GetComponentLocation() - PushDir * (B->Bounds.BoxExtent.Size2D() * 0.9f);
		B->AddImpulseAtLocation(PushDir * ForceN * 100.f * DeltaTime, FMath::Lerp(B->GetCenterOfMass(), End, 0.15f) - FVector(0, 0, 8.f));
		// she cannot outrun it: her speed along the push is held a little over its own
		const float Lim = FVector::DotProduct(Vb, PushDir) + 18.f, Mine = FVector::DotProduct(Velocity, PushDir);
		if (bOldP) { if (Mine > Lim) Velocity -= PushDir * (Mine - Lim); }
		else
		{
			// her pace eased toward the log's (its speed as she feels it, smoothed): never clamped to it frame by frame
			PushLogV = FMath::FInterpTo(PushLogV, FVector::DotProduct(Vb, PushDir), DeltaTime, 6.f);
			const float Want = FMath::Min(Mine, PushLogV + 12.f);
			Velocity += PushDir * (FMath::FInterpTo(Mine, Want, DeltaTime, 10.f) - Mine);
		}
	}
	const FVector Before = UpdatedComponent->GetComponentLocation();
	MoveAndSlide(Velocity * DeltaTime);
	PushPhase += FVector::Dist2D(UpdatedComponent->GetComponentLocation(), Before);
	KeepFloor();
}

void UWPCharMove::PhysTug(float DeltaTime)
{
	// jaws on the stick: she backs away from it (the input's backward part), slowly; when the other end pulls the stick further than the
	// slack from where she holds it, she is drawn toward it (the pup's pull, through the physics), skidding on her braced legs
	const FVector Me = UpdatedComponent->GetComponentLocation();
	FVector Away = (Me - TugPoint) * FVector(1, 1, 0); const float D = Away.Size(); Away = Away.GetSafeNormal();
	const float Back = FMath::Max(0.f, FVector::DotProduct(Acceleration.GetSafeNormal(), Away)) * TugBack;
	Acceleration = Away * Back * GetMaxAcceleration();
	CalcVelocity(DeltaTime, GroundFriction * 1.6f, false, BrakingDecelerationWalking);
	Velocity.Z = 0.f;
	const float Over = D - FVector::Dist2D(TugFrom, Me) - TugSlack;
	if (Over > 0.f) Velocity -= Away * FMath::Min(Over * 6.f, 140.f);         // drawn in
	MoveAndSlide(Velocity * DeltaTime);
	KeepFloor();
}

void UWPCharMove::PhysHold(float DeltaTime)
{
	Acceleration = FVector::ZeroVector;
	CalcVelocity(DeltaTime, GroundFriction * 2.f, false, BrakingDecelerationWalking);
	Velocity.Z = 0.f;
	MoveAndSlide(Velocity * DeltaTime);
	KeepFloor();
}

bool UWPCharMove::IsWalkable(const FHitResult& Hit) const
{
	if (Hit.GetActor() && Hit.GetActor()->IsA<APawn>() && Hit.GetActor() != GetOwner()) return false;
	return Super::IsWalkable(Hit);
}

float UWPCharMove::WaterZ() const { return WPPlan::PoolWater * 100.f; }

bool UWPCharMove::IsInWater() const
{
	if (!UpdatedComponent) return false;
	const FVector C = UpdatedComponent->GetComponentLocation();
	return FVector::Dist2D(C, FVector(WPPlan::Pool.X * 100.f, WPPlan::Pool.Y * 100.f, 0.f)) < WPPlan::PoolR * 100.f + 40.f && C.Z < WaterZ() + 12.f;
}

float UWPCharMove::ImmersionDepth() const
{
	if (!CharacterOwner || !IsInWater()) return 0.f;
	const float Half = CharacterOwner->GetSimpleCollisionHalfHeight(); const float Bottom = UpdatedComponent->GetComponentLocation().Z - Half;
	return FMath::Clamp((WaterZ() - Bottom) / (2.f * Half), 0.f, 1.f);
}

void UWPCharMove::PhysBeam(float DeltaTime)
{
	// a careful walk along the log's top line: the input's part along it drives (eased), a spring holds the body on the line (a round log's
	// walkable band is ~45 cm wide; the floor search alone let a pup drift off its shoulder), and the feet are put on the log's top under
	// the capsule each step (a trace onto the log itself), so it never sinks in at a knot or floats over a hollow
	if (!CharacterOwner) return;
	const FVector Me = UpdatedComponent->GetComponentLocation();
	FVector D = BeamB - BeamA; D.Z = 0.f; BeamLen = D.Size(); if (BeamLen < 1.f) { SetMovementMode(MOVE_Falling); return; }
	D /= BeamLen; const FVector Side(-D.Y, D.X, 0.f);
	BeamS = FVector::DotProduct(Me - BeamA, D); const float Lat = FVector::DotProduct(Me - BeamA, Side);
	const float Want = FMath::Max(0.f, FVector::DotProduct(Acceleration.GetSafeNormal(), D)) * BeamSpeed * FMath::Clamp(Acceleration.Size() / FMath::Max(1.f, GetMaxAcceleration()), 0.f, 1.f);
	float Along = FVector::DotProduct(Velocity, D); Along = FMath::FInterpTo(Along, Want, DeltaTime, 5.f);
	const float LatV = FMath::Clamp(-Lat * 7.f, -45.f, 45.f);
	Velocity = D * Along + Side * LatV;
	FVector Delta = Velocity * DeltaTime;
	const float Half = CharacterOwner->GetSimpleCollisionHalfHeight();
	const FVector Next = Me + Delta;
	FHitResult H; FCollisionQueryParams Q(SCENE_QUERY_STAT(WPBeam), true, CharacterOwner);
	float TopZ = Me.Z - Half;
	if (UPrimitiveComponent* B = BeamBody.Get())
		if (B->LineTraceComponent(H, FVector(Next.X, Next.Y, Next.Z + 80.f), FVector(Next.X, Next.Y, Next.Z - 160.f), Q)) TopZ = H.ImpactPoint.Z;
	Delta.Z = (TopZ + Half + 0.5f) - Me.Z;
	// along and across with the sweep (another pup, the stub), up and down onto the top without it (the capsule touches the log there)
	FHitResult Hit(1.f); FVector Flat = Delta; Flat.Z = 0.f;
	SafeMoveUpdatedComponent(Flat, D.Rotation().Quaternion(), true, Hit);
	if (Hit.bBlockingHit && !(Hit.GetComponent() == BeamBody.Get())) SlideAlongSurface(Flat, 1.f - Hit.Time, Hit.Normal, Hit, false);
	else if (Hit.bBlockingHit) { FHitResult H2; SafeMoveUpdatedComponent(Flat * (1.f - Hit.Time), D.Rotation().Quaternion(), false, H2); }
	FHitResult Hz; SafeMoveUpdatedComponent(FVector(0, 0, Delta.Z), D.Rotation().Quaternion(), false, Hz);
	Velocity.Z = 0.f;
	if (BeamBody.Get()) { FFindFloorResult F; F.SetFromSweep(H, 0.5f, true); CurrentFloor = F; }
}

void UWPCharMove::PhysPaddle(float DeltaTime)
{
	// her own swim (a custom mode: the engine's MOVE_Swimming wants a water volume): fluid friction and braking on the stick's
	// acceleration, the capsule floated at the surface with her back at the water line and a slow bob, swept against the shore and rocks
	PaddleT += DeltaTime;
	CalcVelocity(DeltaTime, 2.2f, true, BrakingDecelerationSwimming);
	Velocity.Z = 0.f;
	const FVector Me = UpdatedComponent->GetComponentLocation();
	const float WantZ = WaterZ() - PaddleSink + 2.0f * FMath::Sin(PaddleT * 2.6f);
	FVector Delta = Velocity * DeltaTime; Delta.Z = FMath::Clamp((WantZ - Me.Z) * FMath::Min(1.f, DeltaTime * 6.f), -60.f * DeltaTime, 60.f * DeltaTime);
	MoveAndSlide(Delta);
}

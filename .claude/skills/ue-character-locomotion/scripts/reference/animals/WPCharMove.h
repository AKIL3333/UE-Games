#pragma once
// The animals' movement component (ue-character-movement). Walking, braking, falling, step-up, floor detection on the real collision (the
// terrain's own triangles, the stones', the log's CoACD hulls), crouching (stalking: a lower capsule), swimming in the pool's water volume and
// moving bases (the pups on the log bridge) are the engine's CharacterMovementComponent. The game adds custom modes run in PhysCustom (the
// skill's pattern: Super::PhysCustom first, CalcVelocity, SafeMoveUpdatedComponent, enter and leave with SetMovementMode):
//  - Push: her shoulder at the log's end, driving it with a force through the physics engine at her pace, against its mass and friction;
//  - Tug:  jaws on the forked stick (a Physics Control control holds it to her head bone), backing away while the other end pulls her in;
//  - Hold: braced in place (a howl, a play bow, waiting on a spot): braked on the floor, facing what she attends to.
// Leaps, the bound up the rock steps, the climb out of the pool and the pounce are root motion sources (WPWolf.cpp); GetMaxSpeed is the
// speed cap per gait and act.
#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "WPCharMove.generated.h"

UENUM() enum class EWPMove : uint8 { None = 0, Push = 1, Tug = 2, Hold = 3, Beam = 4, Paddle = 5 };

UCLASS()
class MYGAME_API UWPCharMove : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	UWPCharMove();
	virtual void PhysCustom(float DeltaTime, int32 Iterations) override;
	virtual float GetMaxSpeed() const override;
	virtual float GetMaxAcceleration() const override;
	/** a four-legged body cannot strafe: on the ground the requested acceleration may lead the body's facing only by a little (a lot when
	 *  slow, so it can turn on the spot), so the velocity, which CalcVelocity's friction steers toward it, turns no faster than the capsule
	 *  turns (RotationRate). bOrientRotationToMovement turns the capsule toward the same clamped acceleration */
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	virtual void OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode) override;
	virtual void HandleImpact(const FHitResult& Hit, float TimeSlice = 0.f, const FVector& MoveDelta = FVector::ZeroVector) override;
	/** the pool under the waterfall is the valley's swimming water: a cylinder at the plan's water level stands in for a water volume (a placed
	 *  volume's builder brush would carry engine material references: the project rules), so the engine's own MOVE_Swimming, buoyancy and fluid
	 *  friction run on it */
	/** never a floor: another animal (an earlier take's fix run left the wolf standing on a pup's capsule, stuck for the rest of the run) */
	virtual bool IsWalkable(const FHitResult& Hit) const override;
	virtual bool IsInWater() const override;
	virtual float ImmersionDepth() const override;
	float WaterZ() const;
	float PushLogV = 0.f;                          // the log's speed along the push, as she feels it (smoothed)
	bool IsCustom(EWPMove M) const { return MovementMode == MOVE_Custom && CustomMovementMode == (uint8)M; }
	bool IsPaddling() const { return IsCustom(EWPMove::Paddle); }
	/** the paddle: how far under the surface the capsule's centre floats (her back at the water line), and its clock for the bob */
	float PaddleSink = 22.f, PaddleT = 0.f;

	/** the quadruped steering above (the wolf and the pups; the deer kept their own) and how far the travel may lead the facing (deg) when
	 *  standing and at speed; SteerCrab is the last step's angle between the requested travel and the facing (deg, for the log) */
	bool bQuadSteer = false; float SteerLeadSlow = 70.f, SteerLeadFast = 12.f, SteerCrab = 0.f;
	/** the gait's top speed this step (cm/s): set by the animal from its gait and act (walk, trot, lope, sprint, stalk) */
	float GaitCap = 600.f;
	/** Push: the body pushed and the way it is driven (unit, world); the force it took this step (N); the stride accumulator (cm) */
	TWeakObjectPtr<class UPrimitiveComponent> Body; FVector PushDir = FVector(1, 0, 0); float ForceN = 0.f, PushPhase = 0.f, PushMaxN = 1800.f, PushPace = 75.f;
	/** Tug: the stick's held point (world, read each step) and the slack before it pulls her in (cm) */
	FVector TugPoint = FVector::ZeroVector, TugFrom = FVector::ZeroVector; float TugSlack = 10.f, TugBack = 0.f;
	/** the beam walk (a pup over the bridged log): along BeamA..BeamB at up to BeamSpeed, held on its line, the feet on its top (a trace
	 *  onto BeamBody); BeamS is how far along it the pup is, for its owner to hop off at the end */
	FVector BeamA = FVector::ZeroVector, BeamB = FVector::ZeroVector; float BeamSpeed = 90.f, BeamS = 0.f, BeamLen = 0.f; TWeakObjectPtr<class UPrimitiveComponent> BeamBody;
	/** the facing held in the custom modes (deg) */
	float HoldYaw = 0.f;
	/** the last shove into a simulated body: where, which way (from it to her), how fast, when (game seconds) */
	FVector BumpAt = FVector::ZeroVector, BumpN = FVector::ZeroVector; float BumpSpeed = 0.f, BumpTime = -1.f;
protected:
	void PhysPush(float DeltaTime);
	void PhysTug(float DeltaTime);
	void PhysHold(float DeltaTime);
	void PhysBeam(float DeltaTime);
	void PhysPaddle(float DeltaTime);
	void MoveAndSlide(const FVector& Delta);
	/** after a custom mode's move: the floor under her (she stays on it; none -> falling) and her movement base */
	void KeepFloor();
};

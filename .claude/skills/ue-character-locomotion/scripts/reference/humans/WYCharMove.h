#pragma once
// The scavenger's movement component (ue-character-movement). Walking, braking, falling, step-up, floor detection on the real collision and
// moving bases are the engine's CharacterMovementComponent; the game adds three custom modes run in PhysCustom (the skill's "Custom
// Movement Modes" pattern: Super::PhysCustom first, CalcVelocity, SafeMoveUpdatedComponent, enter and leave with SetMovementMode):
//  - Push: against a crate or a standing drum, driving it with a force through the physics engine at his pace, against its mass and friction;
//  - Roll: crouched behind a drum lying on its side, pushing its upper back so it rolls ahead of him;
//  - Action: standing to lift, set down, pull the lever or lay the plank: braked to a stop on the floor, facing what he works on.
// Speeds per mode and while carrying come from GetMaxSpeed (the skill's speed cap); the step onto the dock is a root motion source.
#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "WYCharMove.generated.h"

UENUM() enum class EWYCustomMove : uint8 { None = 0, Push = 1, Roll = 2, Action = 3 };

UCLASS()
class MYGAME_API UWYCharMove : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	UWYCharMove();
	virtual void PhysCustom(float DeltaTime, int32 Iterations) override;
	virtual float GetMaxSpeed() const override;
	virtual float GetMaxAcceleration() const override;
	virtual void OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode) override;
	/** the impact hook: a shove into a loose body (a tyre, a fallen board) is recorded for the upper body's reaction */
	virtual void HandleImpact(const FHitResult& Hit, float TimeSlice = 0.f, const FVector& MoveDelta = FVector::ZeroVector) override;
	bool IsCustom(EWYCustomMove M) const { return MovementMode == MOVE_Custom && CustomMovementMode == (uint8)M; }

	/** the body pushed or rolled, the way he drives it (unit, world), the force it took this step (N), the distance pushed (cm) */
	TWeakObjectPtr<class UPrimitiveComponent> PushBody; FVector PushDir = FVector(1, 0, 0); float PushForceN = 0.f, PushPhaseS = 0.f;
	/** the drum rolled away from his hands (it outran him): the hero lets go */
	bool bRolledAway = false;
	/** carrying (a crate or the plank: slower, heavier to start and stop); on the plank (a narrow moving base: careful steps) */
	float CarryKg = 0.f; bool bOnPlank = false;
	/** the action's facing (deg): he turns to what he works on while braked */
	float ActionYaw = 0.f;
	float PushSpeed = 92.f, RollSpeed = 82.f;
	/** the last shove into a simulated body: where, which way (from it to him), how fast he was going, and when (game time) */
	FVector BumpAt = FVector::ZeroVector, BumpN = FVector::ZeroVector; float BumpSpeed = 0.f, BumpTime = -1.f;
protected:
	void PhysPush(float DeltaTime, int32 Iterations, bool bRoll);
	void PhysAction(float DeltaTime, int32 Iterations);
	/** after a custom mode's move: the floor under him (he stays on it; none -> falling) and his movement base */
	void KeepFloor();
};

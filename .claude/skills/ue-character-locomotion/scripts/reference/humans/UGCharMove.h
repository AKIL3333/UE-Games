#pragma once
// (ue-character-movement): the explorer's movement component. Walking, falling, jumping, step-up, floor detection on the real
// collision and moving bases are the engine's CharacterMovementComponent; the game adds two custom modes run in PhysCustom (the skill's
// "Custom Movement Modes" pattern: Super::PhysCustom first, CalcVelocity, SafeMoveUpdatedComponent, enter and leave with SetMovementMode):
//  - Climb: up the rock face on its measured holds, the body kept at the face's depth, the traverse round the bulge;
//  - Push: against the block, driving it with a force through the physics engine and following it at its own pace.
// The mantles are root motion sources (FRootMotionSource_MoveToForce); knocks are a constant-force root motion source.
#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UGCharMove.generated.h"

UENUM() enum class EUGCustomMove : uint8 { None = 0, Climb = 1, Push = 2 };

UCLASS()
class MYGAME_API UUGCharMove : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	UUGCharMove();
	virtual void PhysCustom(float DeltaTime, int32 Iterations) override;
	virtual float GetMaxSpeed() const override;
	virtual void OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode) override;
	/** the skill's impact hook: a shove into a body (the terrace's crates and barrels) is recorded for the upper body's reaction */
	virtual void HandleImpact(const FHitResult& Hit, float TimeSlice = 0.f, const FVector& MoveDelta = FVector::ZeroVector) override;
	bool IsCustom(EUGCustomMove M) const { return MovementMode == MOVE_Custom && CustomMovementMode == (uint8)M; }

	/** the climb: the lane's sideways target (cm) the traverse moves him to, the face's outward normal */
	float ClimbLaneY = 0.f; FVector ClimbN = FVector(-1, 0, 0);
	float ClimbSpeed = 115.f, PushSpeed = 95.f;
	/** the distance climbed and pushed in this mode (cm): the phase of the climb's pulls and of the push's leg drives */
	float ClimbPhaseS = 0.f, PushPhaseS = 0.f;
	/** the push: the block's body and the force it took this step (N), for the log */
	TWeakObjectPtr<class UPrimitiveComponent> PushBody; float PushForceN = 0.f;
	/** filled by the climb when it reaches the top: the game turns it into a mantle (root motion) */
	bool bClimbTopReached = false;
	/** the climb's extra standoff from the rock (cm), grown when he stops rising under a ledge, eased away while he climbs */
	float ClimbBackOff = 0.f, ClimbStallT = 0.f, ClimbLastZ = 0.f, StandRadius = 0.f;
	FVector LastClimbHitN = FVector::ZeroVector; FString LastClimbHitC;
	/** the last shove into a simulated body: where, which way (from it to him), how fast he was going, and when (game time) */
	FVector BumpAt = FVector::ZeroVector, BumpN = FVector::ZeroVector; float BumpSpeed = 0.f, BumpTime = -1.f;
protected:
	void PhysClimb(float DeltaTime, int32 Iterations);
	void PhysPush(float DeltaTime, int32 Iterations);
};

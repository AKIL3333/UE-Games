#pragma once
// The gait engine's private state (AWPAnimal::Impl) and its Physics Control handles (WPPhys.cpp).
#include "CoreMinimal.h"

class AWPAnimal; class UPhysicsControlComponent;

struct FWPGaitImpl
{
	FVector Rest[4];                     // each paw's rest spot in the actor frame (cm; x forward, y right; z 0)
	FVector HeadRest = FVector::ZeroVector;
	/** each paw's reach along the body while planted (cm from its rest spot: lo behind, hi ahead), with the body lowered by RunDrop of its leg
	 *  height and the shoulder blade swung (MeasureSkeleton, from the bone lengths): the gait centres each stance in it and never asks more */
	FVector2D Win[4] = { FVector2D(-20, 20), FVector2D(-20, 20), FVector2D(-20, 20), FVector2D(-20, 20) };
	float RunDrop = 0.07f;
	bool bInit = false, WasAir = false;
	FVector PrevLoc = FVector::ZeroVector; float PrevYaw = 0.f;
	float PrevActorYaw = 0.f;               // the capsule's yaw last step: its turn carries the drawn facing
	FVector PrevVf = FVector::ZeroVector;   // the capsule foot's last velocity (xy), for the body's momentum
	float YawRateS = 0.f, YawRateV = 0.f, SpeedV = 0.f;
	int32 Gait = 0; float SettleWait = 0.f;
	float GPV = 0.f, GRV = 0.f, Hz = 0.f, HzV = 0.f, LeanV = 0.f, SpineYawV = 0.f, TailSide = 0.f, TailSideV = 0.f, RunHeat = 0.f;
	bool WasPlanted[4] = { false, false, false, false }; FVector PrevPaw[4];
	/** the drawn ground under a point (statics and the log; the height grid when nothing is hit), and its normal */
	FVector Ground(const AWPAnimal* A, const FVector& P, FVector* N = nullptr) const;
	/** a paw's ground near the body's support: over an edge (a stone, a step) the spot is drawn in toward Centre (the capsule's foot) */
	FVector GroundNear(const AWPAnimal* A, const FVector& P, const FVector& Centre, FVector* N = nullptr) const;

	// ---- Physics Control (ue-tool-physics-control)
	UPhysicsControlComponent* PCC = nullptr;    // kept alive in the animal's BuildExtras
	FName Chest, HeadB; TArray<FName> SimBones, UpperBM, TailBM;
	bool bPendingHit = false; FVector PendingImpulse = FVector::ZeroVector; FName PendingBone;
	float LastBumpT = -1.f; float PhysBlend = 1.f;
	float HitT = 99.f;
	FVector LookS = FVector::ZeroVector, LookSV = FVector::ZeroVector;   // the eased look point
	float AirPitchS = 0.f, AirPitchV = 0.f;                              // the leap's body pitch, eased (it snapped level the frame a leap ended)                          // since the last knock (s): the simulation is blended in for the hit, then eased out
	FName HoldCtl;                              // a jaw-to-stick control (the tug)
};

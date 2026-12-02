#pragma once
// Our own deterministic rigid-body integrator (no engine physics: pure scripting). Boxes and cylinders, centimetres and seconds.
//  - integration at fixed sub-steps (240 Hz), gravity, linear and angular damping, rolling resistance on cylinders;
//  - contacts: the ground (z 0, exact: a box's lowest corners, a cylinder's lowest rim points, analytic), the plan's static boxes (oriented),
//    the other bodies (each body's surface sample points tested inside the other's shape, both ways), and capsules the game hands in (the
//    hero shoves loose boards aside);
//  - sequential impulses with Coulomb friction and restitution, a positional push-out, sleeping, waking on contact.
// Kinematic bodies (a crate being pushed, a drum being rolled, anything held) are moved by the game and act as infinite mass.
#include "CoreMinimal.h"

enum class EWNShape : uint8 { Box, Cyl };

struct FWNBody
{
	FName Name;
	EWNShape Shape = EWNShape::Box;
	FVector Half = FVector(50.f);           // box: half extents; cylinder: X = radius, Z = half length along local Z (cm)
	float Mass = 10.f, InvMass = 0.1f;
	FVector InvI = FVector(1.f);            // inverse inertia, body axes
	FVector P = FVector::ZeroVector, V = FVector::ZeroVector, W = FVector::ZeroVector;   // cm, cm/s, rad/s (world)
	FQuat Q = FQuat::Identity;
	float Friction = 0.6f, Restitution = 0.25f, LinDamp = 0.02f, AngDamp = 0.08f, RollDamp = 0.6f;
	bool bDynamic = false, bKinematic = false, bAwake = true, bCollideBodies = true, bShovable = false;   // shovable: the hero's legs push it (light debris)
	float SleepT = 0.f, ImpactSpeed = 0.f;  // the hardest contact this step (cm/s), for the game's reactions
	TArray<FVector> Pts;                    // surface sample points (body space)
	FVector AABBMin, AABBMax;
	int32 Group = 0;                        // bodies of one group (the pieces of one crate, at the burst) skip each other for a moment
	float GroupT = 0.f;

	FVector ToWorld(const FVector& L) const { return P + Q.RotateVector(L); }
	FVector ToLocal(const FVector& W_) const { return Q.UnrotateVector(W_ - P); }
	FVector VelAt(const FVector& Wp) const { return V + FVector::CrossProduct(W, Wp - P); }
	FVector Axis() const { return Q.GetAxisZ(); }
};

struct FWNStatic { FVector C, H; FQuat Q; };

struct FWNCapsule { FVector A, B; float R; FVector V; };   // a moving capsule (the hero's body, his feet): pushes bodies, never pushed

class FWNBodies
{
public:
	TArray<FWNBody> B;
	TArray<FWNStatic> S;
	TArray<FWNCapsule> Caps;
	float Gravity = -980.f;
	int32 Substeps = 8;
	int32 Contacts = 0, MaxContacts = 0;
	int32 DebugA = -1, DebugLogs = 0;     // probe: log the contact impulses of this body (a few)

	int32 AddBox(FName Name, const FVector& Size, float MassKg, const FVector& P, const FQuat& Q, bool bDynamic);
	int32 AddCyl(FName Name, float Radius, float Length, float MassKg, const FVector& P, const FQuat& Q, bool bDynamic, int32 Rim = 20);
	void AddStatic(const FVector& C, const FVector& H, float YawDeg);
	void Step(float Dt);
	/** the body's surface height (cm) at a world xy point from above (its top), or false: the hero stands on crates, drums */
	bool TopAt(int32 I, const FVector2D& Xy, float& OutZ) const;
	void Wake(int32 I) { if (B.IsValidIndex(I)) { B[I].bAwake = true; B[I].SleepT = 0.f; } }
private:
	void SubStep(float H);
	void UpdateAABB(FWNBody& Bd);
	struct FContact { int32 A, Bi; FVector P, N; float Depth; FVector Kv; };   // Bi -1: the world; Kv: the other side's velocity (kinematic, capsule)
	TArray<FContact> Cs;
	void Collect();
	void Solve(float H);
	void PointVsBody(int32 Ia, const FVector& Wp, int32 Ib, const FWNBody& Ob);
	static bool InsideBox(const FVector& L, const FVector& Hh, FVector& Nl, float& Depth);
	static bool InsideCyl(const FVector& L, float R, float Hz, FVector& Nl, float& Depth);
};

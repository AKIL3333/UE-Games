// GripHand.h -- REFERENCE IMPLEMENTATION: a hand that closes on an object until it touches, for any rig.
//
// Nothing about the rig is assumed. From the skeleton's reference pose it measures the hand's own axes (along the fingers,
// toward the thumb, out of the palm) and, per finger joint, the local axis a positive turn about which closes it. From
// measure_radii.py it takes how thick each finger segment and the palm really are. Then a finger closes the way a real one does:
// from a relaxed pose, base joint first (the joints after it following), each joint stopping when the finger's skin meets the
// object, the table or the palm, or the joint reaches its natural limit. The fingers end on the surface, never inside it, and a
// finger that misses the object stops at the palm instead of folding into it.
// The result goes to the rig as each finger bone's local transform (CR_GripB's FK finger controls), so the drawn fingers are
// exactly the pose that was checked against the object. (Sending joint positions to a per-finger IK instead was measured to
// land 1.3-7 cm off them, back inside the object.)
#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;

// The shape a hand closes on, in the hand bone's frame (cm). Use the object's real size; a box for cards, notes and cameras.
struct FGripShape
{
	enum class EKind : uint8 { Sphere, Box, Torus, Cylinder };   // Cylinder: round its local Z, Half.X = radius, Half.Z = half length     // Torus: a ring round its local X axis, Half.X = band centre radius, Half.Y = band half thickness
	EKind Kind = EKind::Sphere;
	FTransform Xf;                         // centre and turn, hand frame
	FVector Half = FVector(3.6f);          // sphere: X is the radius; box: half extents
	float Distance(const FVector& P) const; // from P to the surface; negative inside
};

struct FGripFinger
{
	FName Bone[3], Tip;
	FTransform RefLocal[3];                // 01 relative to the hand, 02 to 01, 03 to 02 (reference pose)
	FTransform ParentInHand;               // 01's real parent (the hand, or a metacarpal bone) in the hand frame
	FVector TipLocal = FVector::ZeroVector;
	FVector Axis[3];                       // measured: a positive turn about this local axis closes the joint
	FVector Axis2 = FVector::ZeroVector;   // thumb only: the base's second motion (a positive turn swings it round to oppose the fingers)
	float Radius[3] = { 1.f, 1.f, 1.f };   // measured skin distance from each segment's axis, all round (cm): the table, the palm
	// measured skin distance on the PAD side (toward the palm), the side that touches a held object (measure_radii.py
	// "<bone>_pad"). Not the all-round bulk: on a mannequin the thumb's pad is 0.73 cm from its last bone against 0.90 all round
	// (a 1.7 mm visible gap at "touching"), its base 1.6 against 2.6, and the little finger's pad 1.35 against 1.12 (inside).
	float PadRadius[3] = { 1.f, 1.f, 1.f };
	// the segment's real SKIN (measure_radii.py "skin" lines), in the bone's own frame: a held object is tested against these
	// points, so the fingers stop where the drawn skin meets it (a capsule cannot: a thumb tapers to its tip, bulges at its base)
	TArray<FVector> Skin[3];
	float Cap[3] = { 85.f, 100.f, 75.f };  // natural closing limits (deg)
	float Relaxed[3] = { 0.f, 0.f, 0.f };  // a relaxed hand, deg closed (base joint, middle, end)
	float Open[3] = { 0.f, 0.f, 0.f };     // opened a little just before contact
	bool bThumb = false;
	float KnuckleAlong = 0.f;              // how far along the hand this finger's knuckle sits (its own edge of the palm)
};

class FGripHand
{
public:
	// Side "r" or "l"; Radii: "<bone>" and "palm_<side>" in cm (measure_radii.py), missing entries fall back to 1 cm / 2 cm.
	bool Init(USkeletalMeshComponent* SK, const FString& Side, const TMap<FName, float>& Radii, const TMap<FName, TArray<FVector>>* SkinUVW = nullptr);
	// each finger bone's transform in the hand frame for closing angles A (FK gives only the joint positions)
	void FKX(int32 F, const float A[3], FTransform Out[3], float Swing = 0.f) const;
	// Clearance with the real skin against the shape, for closing angles A
	float ClearA(int32 F, const float A[3], float Swing, const FGripShape* Shape, const FTransform& HandW, float TableZ, float& OutPalm, float* OutShape = nullptr) const;
	// joint positions in the hand frame: 0..2 the joints 01..03, 3 the fingertip, for closing angles A (deg)
	void FK(int32 F, const float A[3], FVector Out[4], float Swing = 0.f) const;
	// the fingertip's pad (its skin on the palm side, ~0.5 cm back from the tip) and the way it faces, hand frame
	void Pad(int32 F, const float A[3], FVector& OutPoint, FVector& OutNormal, float Swing = 0.f) const;
	// bend finger F (and the thumb's base swing) so its pad reaches Target facing WantNormal; returns the miss in cm
	float ReachPad(int32 F, const FVector& Target, const FVector& WantNormal, float A[3], float& Swing) const;
	// the same pose as each finger bone's LOCAL transform (relative to its real parent): what the rig's FK finger controls set
	void Locals(int32 F, const float A[3], FTransform Out[3], float Swing = 0.f) const;
	// the closing angles at which finger F touches: from Start, base joint first; TableZ is a world height (or -1e9 for none)
	void Close(int32 F, const float Start[3], const FGripShape& Shape, const FTransform& HandW, float TableZ, float Margin, float Out[3]) const;
	// opens finger F (every joint together) until it is clear of the shape, the table and the palm: for the relaxed and
	// opening poses while the hand comes in, so no finger brushes through the table or the object on the way
	void Free(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin, float Swing = 0.f) const;
	// a pad that ended short of the object (a designed pinch the thumb cannot quite make): close all its joints together, just
	// until its skin is within [Margin, Margin + 0.07] cm of the object. A pinch 2.5 mm short reads as no hold.
	void Touch(int32 F, float A[3], const FGripShape& Shape, const FTransform& HandW, float TableZ, float Margin, float Swing = 0.f) const;
	// a finger kept out of the way (not gripping): curls it FURTHER until it is clear of the shape, the support under the hand
	// and the palm; only if curling cannot clear it, opens it (Free). Opening a finger that hangs below the hand drives it down.
	void Tuck(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin) const;
	// clears finger F of the shape, the surface under the hand and the palm by the SMALLER change: curling it (Tuck) or opening
	// it (Free). Coming over an object, opening clears it; coming down to a surface, curling does.
	void Clear(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin) const;
	// the smallest skin clearance of finger F's segments (cm, negative = inside) from the shape, the table and the palm
	// X: the finger bones' transforms in the hand frame; with them (and measured skin) the object is tested against the real skin
	float Clearance(int32 F, const FVector Pos[4], const FGripShape* Shape, const FTransform& HandW, float TableZ, float& OutPalm, float* OutShape = nullptr, float* OutTable = nullptr, const FTransform* X = nullptr) const;
	bool bSkin = false;                    // real skin points loaded

	FGripFinger Fing[5];                   // 0 thumb, 1 index, 2 middle, 3 ring, 4 little
	FVector Along = FVector::ZeroVector, Thumb = FVector::ZeroVector, Palm = FVector::ZeroVector;   // hand frame, measured
	float PalmHalf = 2.f, KnuckleAlong = 0.f;
	bool bOk = false;
	static const TCHAR* Names[5];
};

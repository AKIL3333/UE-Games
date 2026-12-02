// ArmLimits.h -- REFERENCE IMPLEMENTATION: what a human arm can do, applied to any hand goal, for any rig.
//
// A Two Bone IK (or PBIK) gives the hand exactly the rotation it is asked for, whatever the forearm and wrist would need to do
// to get there: a palm turned outward, a wrist bent 120 degrees, a forearm wrung round 180. Real arms cannot. This measures,
// for a hand rotation on a given shoulder-elbow-wrist, the angles a person's joints would need:
//   forearm rotation  about the forearm's axis, from the natural neutral (thumb on the side away from the elbow's bend, the
//                     palm facing the body when the elbow is bent): + pronation (palm down), - supination (palm up)
//   wrist             flexion (+, toward the palm) / extension (-), radial (+, toward the thumb) / ulnar (-) deviation,
//                     taken AFTER the forearm's rotation (the wrist is a two-axis joint; it cannot twist)
//   elbow             0 straight .. 145 bent;  shoulder: how far the upper arm points behind the body
// and turns a goal back inside them. Normal adult ranges (CDC Normal Joint Range of Motion study; clinical ROM tables):
// pronation 80, supination 85, wrist flexion 70, extension 60, radial 20, ulnar 30, elbow 145, shoulder extension 50.
// A turn the forearm and wrist cannot make has to come from the elbow and shoulder (where the elbow points): ArmPole scores
// its candidates with Comfort() below, so the arm moves first and the wrist only finishes the turn.
#pragma once
#include "CoreMinimal.h"

struct FArmRanges
{
	float Pron = 80.f, Sup = 85.f;               // forearm rotation, deg
	float Flex = 70.f, Ext = 60.f;               // wrist
	float Radial = 20.f, Ulnar = 30.f;           // wrist
	float Elbow = 145.f, ShoulderBack = 50.f;
};

struct FArmAngles
{
	float Pron = 0.f, Flex = 0.f, Dev = 0.f, Elbow = 0.f, ShoulderBack = 0.f;   // deg (signs as above)
	float Over = 0.f;                                                            // the worst excess over any range, deg
	const TCHAR* Worst = TEXT("-");
};

namespace ArmLimits
{
	// S, E, W: shoulder, elbow, wrist (world). Q: the hand bone's world rotation. Thumb, Along: the hand's measured axes in the
	// hand bone's own frame (toward the thumb, along the fingers). Side: +1 right arm, -1 left. Fw: the body's forward.
	FArmAngles Measure(const FVector& S, const FVector& E, const FVector& W, const FQuat& Q, const FVector& Thumb, const FVector& Along,
		float Side, const FVector& Fw, const FArmRanges& R = FArmRanges());
	// the nearest hand rotation inside the ranges: the forearm's rotation clamped, then the wrist's bend
	FQuat Clamp(const FVector& S, const FVector& E, const FVector& W, const FQuat& Q, const FVector& Thumb, const FVector& Along,
		float Side, const FArmRanges& R = FArmRanges());
	// 0 at the neutral, ~1 at a range's end, steeply more past it: how hard a pose is for the arm
	float Comfort(const FArmAngles& A, const FArmRanges& R = FArmRanges());
}

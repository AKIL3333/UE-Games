// GripScene.cpp -- REFERENCE IMPLEMENTATION of a grip scene (adapt the class, asset paths and object to your game).
// The members it uses (GSK, GSrc, GCR, GBall, cameras, measurement accumulators, GHandLocal) are declared on the game mode; see the
// names below. Nothing here assumes a rig's bone axes: the hand's frame and the body's frame are measured from the skeleton.
// Example scene: a character picks a ball off a table and shows a seam-up grip (index and middle fingers either
// side of the seam, thumb underneath on the seam, ring finger along the side), two ways, with the same timing, path and cameras:
//   -gripmode=A  the normal approach: CR_GripA's Two Bone IK puts the hand on the grip, the fingers close with the library's
//                torch-holding pose (the StandGrip clip), the ball is attached to the hand at a fixed offset.
//   -gripmode=B  this skill's grip: the body pose first (head, spine, collarbones), Two Bone IK arms with a collision-aware
//                pole inside ArmLimits, the fingers set as FK from GripHand (closed onto the measured skin).
//                build_grip_rigs.py with GRIP_ARM=pbik and GRIP_FINGERS=ik rebuilds the older PBIK modes for comparison.
// Logged each frame after the pick-up: finger penetration into the ball, pad gaps, the two fingers' distance from the seam.
#include "GripTestGameMode.h"      // the bench's game mode: see GripSceneMembers.h for the members used here
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/SkeletalMesh.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/SkeletalMeshActor.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "ControlRigComponent.h"
#include "ControlRig.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "GripHand.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"

#define GLOG(Fmt, ...) UE_LOG(LogTemp, Display, TEXT(Fmt), ##__VA_ARGS__)

namespace
{
	const float R = 3.6f;          // ball radius, cm
	const FVector OTable(-24.f, 30.f, 100.f), ODisp(-17.f, 37.f, 128.f);
	float Smooth(float x) { x = FMath::Clamp(x, 0.f, 1.f); return x * x * (3.f - 2.f * x); }
	// the other fingers during a tip pinch: tucked toward the palm, out of the way (middle, ring, little)
	const float RTuck[3][3] = { {50, 70, 45}, {55, 75, 50}, {60, 80, 55} };
	FQuat FrameQ(const FVector& X, const FVector& Y, const FVector& Z) { return FQuat(FMatrix(X, Y, Z, FVector::ZeroVector)); }
}

FQuat AGripTestGameMode::RingFacing() const
{
	// the ring's axis (its local X) toward the character: the body's forward, flat (the character faces +Y in this scene)
	return FQuat(FVector::UpVector, FMath::DegreesToRadians(90.f));
}

void AGripTestGameMode::GripFrame(float t, FVector& O, FVector& L, FVector& P, FVector& F) const
{
	if (GObj == TEXT("ring"))
	{
		// the ring stands in its box; it is lifted to ~30 cm in front of the eyes and turned there by rolling the forearm
		const float k = Smooth((t - 2.7f) / 1.5f);
		const FVector Disp(-11.f, 30.f, 132.f);          // in front of the face, below the eyes, the elbow bent
		const FVector C = FMath::Lerp(GRingRest, Disp, k) + FVector(0, -4.f, 5.f) * FMath::Sin(k * PI);
		// as it comes up its face tips up toward the eyes; then a small turn left and right to see the band (a person turns
		// it a little at the wrist and moves the elbow and shoulder for the rest: the arm solve does that)
		FQuat Rot = FQuat(FVector::UpVector, FMath::DegreesToRadians(-10.f * k)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-35.f * k));
		if (t > 4.2f) Rot = FQuat(FVector::UpVector, FMath::DegreesToRadians(25.f * FMath::Sin((t - 4.2f) * 1.2f))) * Rot;
		Rot = Rot * RingFacing();
		O = C + Rot.RotateVector(FVector(0, 0, GHalf.X));                     // the top of the band
		L = Rot.RotateVector(FVector(GRingSign, 0, 0));                        // the pinch line: across the band, along the ring's axis
		F = FMath::Lerp(FVector(0, 0.55f, -0.83f), FVector(-0.25f, 0.6f, 0.75f), k).GetSafeNormal();   // fingers down at the box, up to show it
		P = FVector::CrossProduct(F, L).GetSafeNormal();
		return;
	}
	// the grip frame: L = across the fingers towards the thumb (the seam's normal), P = from the palm to the ball, F = along the fingers
	const bool bCard = GObj == TEXT("card");
	// a card: palm down over the part hanging off the ledge, fingers forward onto its top, the thumb closing in underneath
	// a card: a lateral (key) pinch, edge-on: thumb up (L = the card's normal), palm toward the body's midline, fingers forward;
	// the side of the hooked index under the card, the thumb pad on top
	const FQuat QTable = bCard ? FrameQ(FVector(0, 0, 1), FVector(1, 0, 0), FVector(0, 1, 0)) : FrameQ(FVector(1, 0, 0), FVector(0, 0.6f, -0.8f), FVector(0, 0.8f, 0.6f));
	const FQuat QDisp = bCard ? QTable : FrameQ(FVector(1, 0, 0), FVector(0, 1, 0), FVector(0, 0, 1));
	const float k = Smooth((t - 2.7f) / 1.5f);
	FQuat Q = FQuat::Slerp(QTable, QDisp, k);
	FVector ORest(OTable.X, OTable.Y, OTable.Z - R + GHalf.Z);              // on the table top, whatever its size
	if (bCard) ORest = FVector(OTable.X - GHalf.X + 1.2f, OTable.Y, OTable.Z - R + 4.f + GHalf.Z);   // 1.2 cm in from the overhanging edge
	O = FMath::Lerp(ORest, ODisp, k) + FVector(0, -6.f, 6.f) * FMath::Sin(k * PI);
	if (t > 4.2f)
	{
		// the character turns the ball a little to show the grip: a slow yaw sway and a wrist cock
		const float s = t - 4.2f;
		Q = FQuat(FVector::UpVector, FMath::DegreesToRadians(20.f * FMath::Sin(s * 1.3f))) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-8.f * FMath::Sin(s * 0.9f))) * Q;
	}
	L = Q.GetAxisX(); P = Q.GetAxisY(); F = Q.GetAxisZ();
}

FQuat AGripTestGameMode::MeasureHandFrame() const
{
	// The hand bone's own axes differ by rig (MakeHuman: thumb side +X, palm +Y, fingers +Z; the UE-named CC0 mannequin: thumb
	// side +Y, palm -X, fingers +Z). Hard-coding one rig's axes turns the hand 90 degrees on another: the palm faces sideways and
	// the fingers cannot reach the object. So measure them, in the hand bone's frame, from the knuckles (rigid children of the
	// hand, so any animation gives the same answer): F = wrist to middle knuckle, T = little-finger knuckle to index knuckle
	// (toward the thumb), P = F x T (out of the palm). The result maps the grip frame's (L, P, F) onto these hand-local axes.
	const FTransform H = GSK->GetSocketTransform(TEXT("hand_r"), RTS_World);
	const FVector Fl = H.InverseTransformPosition(GSK->GetSocketLocation(TEXT("middle_01_r"))).GetSafeNormal();
	FVector Tl = H.InverseTransformPosition(GSK->GetSocketLocation(TEXT("index_01_r"))) - H.InverseTransformPosition(GSK->GetSocketLocation(TEXT("pinky_01_r")));
	Tl = (Tl - FVector::DotProduct(Tl, Fl) * Fl).GetSafeNormal();
	const FVector Pl = FVector::CrossProduct(Fl, Tl);
	// the palm must face the side the thumb folds to; if not, this is a mirrored (left) hand and the grip must be mirrored too
	const FVector Th = H.InverseTransformPosition(GSK->GetSocketLocation(TEXT("thumb_03_r")));
	if (FVector::DotProduct(Th, Pl) < 0.f) GLOG("GRIP_PROBLEM the measured palm faces away from the thumb: a mirrored hand (mirror the grip)");
	GLOG("GRIP_GRIP hand frame (hand_r local): thumb side %s, palm %s, fingers %s", *Tl.ToString(), *Pl.ToString(), *Fl.ToString());
	return FrameQ(Tl, Pl, Fl);
}

// -object=ball (default) | box: the held object's shape, in the hand frame given (no scale: distances stay in cm)
FGripShape AGripTestGameMode::ObjShape(const FTransform& HandFrame) const
{
	FGripShape S;
	S.Kind = GObj == TEXT("ball") ? FGripShape::EKind::Sphere : GObj == TEXT("ring") ? FGripShape::EKind::Torus : GObj == TEXT("bat") ? FGripShape::EKind::Cylinder : FGripShape::EKind::Box;
	S.Half = GHalf;
	// (the bat's origin is the top of its handle; the handle's centre is half its length down local -Z)
	const FVector Off = GObj == TEXT("bat") ? GBall->GetComponentQuat().RotateVector(FVector(0, 0, -GHalf.Z)) : FVector::ZeroVector;
	S.Xf = FTransform(GBall->GetComponentQuat(), GBall->GetComponentLocation() + Off).GetRelativeTransform(HandFrame);
	return S;
}

// how far the object reaches from its centre along a world direction, at rest (flat on the table): the knuckle gap is measured
// from there
float AGripTestGameMode::ObjExtent(const FVector& Dir) const
{
	if (GObj == TEXT("ball")) return GHalf.X;
	return FMath::Abs(Dir.X) * GHalf.X + FMath::Abs(Dir.Y) * GHalf.Y + FMath::Abs(Dir.Z) * GHalf.Z;
}

void AGripTestGameMode::BodyFrame(FVector& Pv, FVector& Nk, FVector& Up, FVector& Fw, FVector& Rt) const
{
	// the body's own frame, measured every frame: up the spine, forward from the feet (heel to toe), across
	Pv = GSK->GetSocketLocation(TEXT("pelvis")); Nk = GSK->GetSocketLocation(TEXT("neck_01"));
	Up = (Nk - Pv).GetSafeNormal();
	Fw = GSK->GetSocketLocation(TEXT("ball_r")) - GSK->GetSocketLocation(TEXT("foot_r")) + GSK->GetSocketLocation(TEXT("ball_l")) - GSK->GetSocketLocation(TEXT("foot_l"));
	Fw = (Fw - FVector::DotProduct(Fw, Up) * Up).GetSafeNormal();
	Rt = FVector::CrossProduct(Up, Fw);
}

float AGripTestGameMode::TorsoClearance(const FVector& Ua, const FVector& Fa, const FVector& Hd, const TCHAR** Where) const
{
	// the arm (the upper arm from 40 % down: above that the shoulder's own bulk meets the chest, as on a person; then the forearm), each with its
	// measured thickness, against the torso: an elliptic cylinder from the pelvis to the neck with the measured half depth and
	// half width (a chest is not round). Negative = the arm's skin is inside the torso.
	auto Rad = [this](const TCHAR* N, float D) { const float* V = GRadii.Find(FName(N)); return V ? *V : D; };
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const float Dp = Rad(TEXT("torso_depth"), 11.f), Wd = Rad(TEXT("torso_width"), 16.f), Ht = FVector::Dist(Pv, Nk);
	float Best = 1e9f;
	for (int32 k = 0; k <= 16; ++k)
	{
		const float u = k / 16.f;
		const bool bFore = u > 0.5f;
		const FVector Pt = bFore ? FMath::Lerp(Fa, Hd, (u - 0.5f) * 2.f) : FMath::Lerp(Ua + (Fa - Ua) * 0.4f, Fa, u * 2.f);
		const FVector Q = Pt - Pv;
		const float h = FVector::DotProduct(Q, Up);
		if (h < 0.f || h > Ht) continue;
		const float e = FMath::Sqrt(FMath::Square(FVector::DotProduct(Q, Fw) / Dp) + FMath::Square(FVector::DotProduct(Q, Rt) / Wd));
		const float Gap = (e - 1.f) * FMath::Min(Dp, Wd) - Rad(bFore ? TEXT("lowerarm_r") : TEXT("upperarm_r"), 5.f);
		if (Gap < Best) { Best = Gap; if (Where) *Where = bFore ? TEXT("forearm") : TEXT("upper arm"); }
	}
	return Best;
}

// Both arms use the same three functions: bLeft picks the bones, the measured hand and the elbow's own state.
FVector AGripTestGameMode::ElbowFor(const FVector& W, float Ang, bool bLeft, const FVector* SOver) const
{
	// With the shoulder S and the wrist W fixed, the elbow can only lie on a circle round the S-W line; Ang = 0 is the natural
	// direction (down, out to the side, a little back, in the body's frame)
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const TCHAR* Sx = bLeft ? TEXT("_l") : TEXT("_r");
	const FVector S0 = GSK->GetSocketLocation(*(FString(TEXT("upperarm")) + Sx));
	const FVector S = SOver ? *SOver : S0;
	const FVector El = GSK->GetSocketLocation(*(FString(TEXT("lowerarm")) + Sx)), Hd = GSK->GetSocketLocation(*(FString(TEXT("hand")) + Sx));
	const float A = FVector::Dist(S0, El), B = FVector::Dist(El, Hd);
	FVector Side = S - GSK->GetSocketLocation(bLeft ? TEXT("upperarm_r") : TEXT("upperarm_l"));
	Side = (Side - FVector::DotProduct(Side, Up) * Up).GetSafeNormal();      // out, on this arm's side
	const FVector U = (W - S).GetSafeNormal();
	const float D = FMath::Clamp(FVector::Dist(S, W), 0.05f * (A + B), 0.98f * (A + B));
	const float CosA = FMath::Clamp((A * A + D * D - B * B) / (2.f * A * D), -1.f, 1.f);
	const FVector C = S + U * (A * CosA);
	const float Rr = A * FMath::Sqrt(1.f - CosA * CosA);
	FVector N0 = -Up * 1.0f + Side * 0.6f - Fw * 0.45f;
	N0 = (N0 - FVector::DotProduct(N0, U) * U).GetSafeNormal();
	const FVector V0 = FVector::CrossProduct(U, N0) * (bLeft ? -1.f : 1.f);   // + swings the elbow up and back on both sides
	const float R0 = FMath::DegreesToRadians(Ang);
	return C + Rr * (N0 * FMath::Cos(R0) + V0 * FMath::Sin(R0));
}

FVector AGripTestGameMode::ArmPole(const FVector& W, float Dt, const FQuat* HandQ, bool bLeft)
{
	// Where the elbow points (the pole). Swinging the elbow round the shoulder-wrist line never moves the hand, but it does turn
	// the forearm: it is how a person turns a held thing without wringing the wrist (raise the elbow, swing it out). So every
	// candidate swing is scored: the arm 1 cm clear of the torso (a hard limit); with the hand's rotation given, what the forearm
	// and wrist would need for it (ArmLimits: comfort near neutral, steeply worse past a joint's range); and a small cost for
	// leaving the natural elbow, so the elbow moves only as much as the turn needs. A critically damped spring eases the angle, so
	// the elbow never jumps; the pole sits one upper arm beyond the elbow, never near the S-W line (there the elbow's plane flips).
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const FGripHand& Hh = bLeft ? GHandL : GHand;
	const float Sd = bLeft ? -1.f : 1.f;
	float& Ang0 = bLeft ? GPoleAngL : GPoleAng; float& Vel = bLeft ? GPoleVelL : GPoleVel; bool& b0 = bLeft ? bPole0L : bPole0;
	const FVector S = GSK->GetSocketLocation(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"));
	const float A = FVector::Dist(S, GSK->GetSocketLocation(bLeft ? TEXT("lowerarm_l") : TEXT("lowerarm_r")));
	float Want = 0.f, BestCost = 1e9f;
	for (int32 k = -36; k < 36; ++k)
	{
		const float Ang = 5.f * k;
		const FVector E = ElbowFor(W, Ang, bLeft);
		const float Cl = TorsoClearance(S, E, W, nullptr);
		// the body is a hard limit, never traded for comfort: any candidate inside the torso loses to every one outside it
		float Cost = 0.35f * FMath::Square(Ang / 90.f) + (Cl < 1.f ? 1000.f + 50.f * (1.f - Cl) : 0.f) + ShoulderEffort(S, E);
		if (HandQ && Hh.bOk) Cost += ArmLimits::Comfort(ArmLimits::Measure(S, E, W, *HandQ, Hh.Thumb, Hh.Along, Sd, Fw));
		else Cost += FMath::Max(0.f, FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-FVector::DotProduct((E - S).GetSafeNormal(), Fw), -1.f, 1.f))) - 50.f) * 0.25f;
		if (b0) Cost += 0.15f * FMath::Abs(FMath::UnwindDegrees(Ang - Ang0)) / 90.f;   // stay near last frame's choice
		if (Cost < BestCost) { BestCost = Cost; Want = Ang; }
	}
	if (!b0) { b0 = true; Ang0 = Want; Vel = 0.f; }
	Want = Ang0 + FMath::UnwindDegrees(Want - Ang0);
	{
		// the elbow travels to its new angle the way round that stays clear of the torso: the shorter arc can sweep the arm
		// through the body for a frame or two
		auto ArcClear = [&](float To)
		{
			float Mn = 1e9f;
			for (int32 q = 1; q <= 8; ++q) Mn = FMath::Min(Mn, TorsoClearance(S, ElbowFor(W, FMath::Lerp(Ang0, To, q / 8.f), bLeft), W, nullptr));
			return Mn;
		};
		if (FMath::Abs(Want - Ang0) > 20.f)
		{
			const float Other = Want > Ang0 ? Want - 360.f : Want + 360.f;
			const float Cs = ArcClear(Want), Co = ArcClear(Other);
			if (Cs < 0.f && Co > Cs + 1.f) Want = Other;
		}
	}
	const float Om = 2.f * PI * 1.5f;                                   // ~1.5 Hz: settles in about a third of a second
	Vel += (Om * Om * (Want - Ang0) - 2.f * Om * Vel) * Dt;
	Ang0 += Vel * Dt;
	const FVector E = ElbowFor(W, Ang0, bLeft);
	(bLeft ? GElbowL : GElbow) = E;
	const float D = FMath::Clamp(FVector::Dist(S, W), 1.f, 1e9f);
	const FVector C = S + (W - S) / D * FVector::DotProduct(E - S, (W - S) / D);
	return E + (E - C).GetSafeNormal() * A;
}

FTransform AGripTestGameMode::LimitHand(FTransform HT, const FVector& PivotLocal, float Dt, bool bLeft)
{
	// the elbow first (it takes as much of the turn as it can), then whatever the forearm and wrist still cannot do is taken out
	// of the goal: turned back to the nearest pose inside their ranges, about the grip point. Moving the wrist moves the forearm,
	// so this is repeated until it settles.
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const FGripHand& Hh = bLeft ? GHandL : GHand;
	const float Sd = bLeft ? -1.f : 1.f;
	const TCHAR* PoleCtl = bLeft ? TEXT("pole_l_ctl") : TEXT("pole_ctl");
	const FVector S = GSK->GetSocketLocation(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"));
	const FVector El = GSK->GetSocketLocation(bLeft ? TEXT("lowerarm_l") : TEXT("lowerarm_r"));
	const float A = FVector::Dist(S, El), Len = A + FVector::Dist(El, GSK->GetSocketLocation(bLeft ? TEXT("hand_l") : TEXT("hand_r")));
	{
		// within reach: a straight arm has no elbow (and no forearm frame); a goal past 95 % of the arm's length is brought in
		// along the shoulder line (a held object is shown nearer, a reach stops short)
		const float D = FVector::Dist(S, HT.GetLocation());
		if (D > 0.95f * Len) { GReachShort = FMath::Max(GReachShort, D - 0.95f * Len); HT.SetLocation(S + (HT.GetLocation() - S) * (0.95f * Len / D)); }
	}
	const FQuat Q0 = HT.GetRotation();
	if (!FParse::Param(FCommandLine::Get(), TEXT("noclavicle"))) ChooseClavicle(HT.GetLocation(), Q0, bLeft);
	ArmPole(HT.GetLocation(), Dt, &Q0, bLeft);
	const float Ang = bLeft ? GPoleAngL : GPoleAng;
	FArmRanges Safe; Safe.Pron -= 3.f; Safe.Sup -= 3.f; Safe.Flex -= 3.f; Safe.Ext -= 3.f; Safe.Radial -= 3.f; Safe.Ulnar -= 3.f;   // 3 deg inside
	for (int32 it = 0; it < 4; ++it)
	{
		const FVector W = HT.GetLocation(), E = ElbowFor(W, Ang, bLeft);
		const FArmAngles Aa = ArmLimits::Measure(S, E, W, HT.GetRotation(), Hh.Thumb, Hh.Along, Sd, Fw);
		if (it == 0) GWristClamp = FMath::Max(GWristClamp, Aa.Over);
		if (ArmLimits::Measure(S, E, W, HT.GetRotation(), Hh.Thumb, Hh.Along, Sd, Fw, Safe).Over < 0.25f) break;
		const FQuat Qc = ArmLimits::Clamp(S, E, W, HT.GetRotation(), Hh.Thumb, Hh.Along, Sd, Safe);
		const FQuat Dq = (Qc * HT.GetRotation().Inverse()).GetNormalized();
		const FVector Piv = HT.TransformPosition(PivotLocal);
		HT.SetLocation(Piv + Dq.RotateVector(HT.GetLocation() - Piv)); HT.SetRotation(Qc);
	}
	// the pole for where the wrist finally is (moving the wrist moved the elbow's circle): the drawn elbow is the planned one
	{
		const FVector W = HT.GetLocation(), E = ElbowFor(W, Ang, bLeft);
		const FVector U = (W - S).GetSafeNormal(), C = S + U * FVector::DotProduct(E - S, U);
		(bLeft ? GElbowL : GElbow) = E;
		GCR->SetControlTransform(PoleCtl, FTransform(E + (E - C).GetSafeNormal() * A), EControlRigComponentSpace::WorldSpace);
	}
	return HT;
}

// Holding the upper arm up is work (the shoulder carries the whole arm): free up to ~45 deg from hanging, then steeply more, so
// the elbow is raised "a little" to help a turn, not held out at shoulder height
float AGripTestGameMode::ShoulderEffort(const FVector& S, const FVector& E) const
{
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const float Elev = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(-FVector::DotProduct((E - S).GetSafeNormal(), Up), -1.f, 1.f)));
	return 1.5f * FMath::Square(FMath::Max(0.f, Elev - 45.f) / 45.f);
}

// A batting swing's torso turn (deg, + toward the right side): into the backlift, through the hit, round into the follow-through
float AGripTestGameMode::BatTorsoYaw(float t) const
{
	static const float K[5][2] = { {1.0f, 0.f}, {1.8f, 25.f}, {2.2f, -10.f}, {2.8f, -55.f}, {9.f, -55.f} };
	for (int32 k = 0; k < 4; ++k)
		if (t < K[k + 1][0]) return FMath::Lerp(K[k][1], K[k + 1][1], Smooth((t - K[k][0]) / (K[k + 1][0] - K[k][0])));
	return K[4][1];
}

// How hard a hand goal is for an arm with the best elbow for it (no state): torso hard limit, then forearm/wrist comfort
float AGripTestGameMode::ArmCost(const FVector& W, const FQuat& Q, bool bLeft, FArmAngles* OutA, float* OutAng, const FVector* SOver) const
{
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const FGripHand& Hh = bLeft ? GHandL : GHand;
	const FVector S = SOver ? *SOver : GSK->GetSocketLocation(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"));
	float Best = 1e9f;
	for (int32 k = -18; k < 18; ++k)
	{
		const float Ang = 10.f * k;
		const FVector E = ElbowFor(W, Ang, bLeft, SOver);
		const float Cl = TorsoClearance(S, E, W, nullptr);
		const FArmAngles Aa = ArmLimits::Measure(S, E, W, Q, Hh.Thumb, Hh.Along, bLeft ? -1.f : 1.f, Fw);
		const float C = 0.35f * FMath::Square(Ang / 90.f) + (Cl < 1.f ? 1000.f + 50.f * (1.f - Cl) : 0.f) + ShoulderEffort(S, E) + ArmLimits::Comfort(Aa);
		if (C < Best) { Best = C; if (OutA) *OutA = Aa; if (OutAng) *OutAng = Ang; }
	}
	return Best;
}

// The body under the arms: the torso turned about the body's up axis (TorsoYaw, deg, + toward the right side), spread over the
// three spine bones; each collarbone turned so its shoulder comes forward (protraction) and up (elevation) as far as the arm's
// reach needs (GClav, chosen with the elbow in ChooseClavicle); and the head turned to look at LookAt (null = straight ahead),
// shared 40/60 by the neck and the head and kept inside a neck's range (turn 70, up 40, down 45). The animation's own pose is
// kept underneath: each bone's local transform is the animation's, turned. Goes to the rig's body FK controls (applied before
// the arm IK, so the arms solve from the moved shoulders).
void AGripTestGameMode::BodyPose(float TorsoYaw, const FVector* LookAt, float Dt)
{
	static const TCHAR* Bn[7] = { TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03"), TEXT("clavicle_l"), TEXT("clavicle_r"), TEXT("neck_01"), TEXT("Head") };
	const FTransform Cw = GSK->GetComponentTransform();
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const FVector UpC = Cw.InverseTransformVectorNoScale(Up), FwC = Cw.InverseTransformVectorNoScale(Fw);
	GTorsoYawNow = TorsoYaw;
	FTransform Src[7]; FName Par[7];
	for (int32 i = 0; i < 7; ++i) { Src[i] = GSrc->GetSocketTransform(Bn[i], RTS_Component); Par[i] = GSK->GetParentBone(Bn[i]); }
	if (!bBody0)
	{
		bBody0 = true;
		GHeadFwdLocal = Src[6].GetRotation().UnrotateVector(FwC).GetSafeNormal();
		const FTransform HeadW = GSK->GetSocketTransform(TEXT("Head"), RTS_World);
		GEyeLocal = HeadW.InverseTransformPosition(HeadW.GetLocation() + Fw * 11.f + Up * 6.f);
	}
	const FQuat Torso(UpC, FMath::DegreesToRadians(TorsoYaw));
	float WantYaw = 0.f, WantPitch = 0.f;
	if (LookAt)
	{
		const FVector EyeC = Cw.InverseTransformPosition(GSK->GetSocketTransform(TEXT("Head"), RTS_World).TransformPosition(GEyeLocal));
		const FVector D = (Cw.InverseTransformPosition(*LookAt) - EyeC).GetSafeNormal();
		const FVector F0 = Torso.RotateVector(Src[6].GetRotation().RotateVector(GHeadFwdLocal));
		const FVector Fh = (F0 - FVector::DotProduct(F0, UpC) * UpC).GetSafeNormal(), Dh = (D - FVector::DotProduct(D, UpC) * UpC).GetSafeNormal();
		WantYaw = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(FVector::CrossProduct(Fh, Dh), UpC), FVector::DotProduct(Fh, Dh)));
		WantPitch = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(FVector::DotProduct(D, UpC), -1.f, 1.f)) - FMath::Asin(FMath::Clamp(FVector::DotProduct(F0, UpC), -1.f, 1.f)));
		WantYaw = FMath::Clamp(WantYaw, -70.f, 70.f); WantPitch = FMath::Clamp(WantPitch, -45.f, 40.f);
	}
	GLookYaw = FMath::FInterpTo(GLookYaw, WantYaw, Dt, 5.f); GLookPitch = FMath::FInterpTo(GLookPitch, WantPitch, Dt, 5.f);
	for (int32 sd = 0; sd < 2; ++sd) { GClav[sd].X = FMath::FInterpTo(GClav[sd].X, GClavWant[sd].X, Dt, 6.f); GClav[sd].Y = FMath::FInterpTo(GClav[sd].Y, GClavWant[sd].Y, Dt, 6.f); }
	if ((GN % 30) == 11) GLOG("GRIP_LOOK t=%.2f torso %.0f, head turn %.0f (wants %.0f), up %.0f (wants %.0f); shoulders forward/up: left %.0f/%.0f right %.0f/%.0f", T, TorsoYaw, GLookYaw, WantYaw, GLookPitch, WantPitch, GClav[1].X, GClav[1].Y, GClav[0].X, GClav[0].Y);
	TMap<FName, FTransform> NewCS;          // the turned bones, component space
	for (int32 i = 0; i < 7; ++i)
	{
		FQuat Turn(UpC, FMath::DegreesToRadians(TorsoYaw * (i < 3 ? (i + 1) / 3.f : 1.f)));
		if (i == 3 || i == 4)
		{
			// the collarbone: its shoulder end swung forward and up about the collarbone's base
			const int32 sd = i == 4 ? 0 : 1;
			const FVector Sh = GSrc->GetSocketTransform(sd == 0 ? TEXT("upperarm_r") : TEXT("upperarm_l"), RTS_Component).GetLocation();
			const FVector V = Torso.RotateVector(Sh - Src[i].GetLocation()).GetSafeNormal();
			const FQuat Prot(FVector::CrossProduct(V, FwC).GetSafeNormal(), FMath::DegreesToRadians(GClav[sd].X));
			const FQuat Elev(FVector::CrossProduct(Prot.RotateVector(V), UpC).GetSafeNormal(), FMath::DegreesToRadians(GClav[sd].Y));
			Turn = Elev * Prot * Turn;
		}
		if (i >= 5)
		{
			const float w = i == 5 ? 0.4f : 1.f;
			const FVector F0 = Torso.RotateVector(Src[6].GetRotation().RotateVector(GHeadFwdLocal));
			const FVector Side = FVector::CrossProduct(UpC, F0).GetSafeNormal();
			Turn = FQuat(UpC, FMath::DegreesToRadians(GLookYaw * w)) * FQuat(Side, FMath::DegreesToRadians(-GLookPitch * w)) * Turn;
		}
		const FTransform SrcPar = GSrc->GetSocketTransform(Par[i], RTS_Component);
		const FTransform* NewPar = NewCS.Find(Par[i]);
		const FTransform ParNow = NewPar ? *NewPar : SrcPar;
		const FTransform Local = Src[i].GetRelativeTransform(SrcPar);
		const FTransform Lc(ParNow.GetRotation().Inverse() * (Turn * Src[i].GetRotation()).GetNormalized(), Local.GetLocation(), Local.GetScale3D());
		GCR->SetControlTransform(*(FString(Bn[i]) + TEXT("_fk")), Lc, EControlRigComponentSpace::RigSpace);
		NewCS.Add(Bn[i], Lc * ParNow);
	}
	GCR->SetControlFloat(TEXT("body_weight"), Smooth((T - 0.05f) / 0.4f));
}

// How far each shoulder should come forward (protraction) and up (elevation) for a hand goal: the collarbone swings the shoulder
// about its base; each candidate is scored by the arm's cost from there (ArmCost: the torso a hard limit, then forearm and wrist
// comfort) plus the effort of holding the shoulder out. A reach across the body is impossible without it: the arm meets the chest.
void AGripTestGameMode::ChooseClavicle(const FVector& W, const FQuat& Q, bool bLeft)
{
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	const FVector C = GSK->GetSocketLocation(bLeft ? TEXT("clavicle_l") : TEXT("clavicle_r"));
	const FTransform Cw = GSK->GetComponentTransform();
	const FVector Ssrc = Cw.TransformPosition(GSrc->GetSocketTransform(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"), RTS_Component).GetLocation());
	const FVector Csrc = Cw.TransformPosition(GSrc->GetSocketTransform(bLeft ? TEXT("clavicle_l") : TEXT("clavicle_r"), RTS_Component).GetLocation());
	const FVector V0 = FQuat(Up, FMath::DegreesToRadians(GTorsoYawNow)).RotateVector(Ssrc - Csrc);
	float Best = 1e9f; FVector2D Pick(0.f, 0.f);
	for (int32 p = 0; p <= 30; p += 10)
		for (int32 e = 0; e <= 30; e += 10)
		{
			const FQuat Prot(FVector::CrossProduct(V0.GetSafeNormal(), Fw).GetSafeNormal(), FMath::DegreesToRadians(p));
			const FVector V1 = Prot.RotateVector(V0);
			const FVector V2 = FQuat(FVector::CrossProduct(V1.GetSafeNormal(), Up).GetSafeNormal(), FMath::DegreesToRadians(e)).RotateVector(V1);
			const FVector S2 = C + V2;
			const float Cst = ArmCost(W, Q, bLeft, nullptr, nullptr, &S2) + 0.5f * FMath::Square(p / 30.f) + 0.5f * FMath::Square(e / 30.f);
			if (Cst < Best) { Best = Cst; Pick = FVector2D(p, e); }
		}
	GClavWant[bLeft ? 1 : 0] = Pick;
}

// How far the eye's line to the object clears the hand: the hand's joints (knuckle, every finger joint and tip, the wrist) as
// spheres of their measured thickness, against the segment from the eye to 2.5 cm short of the object. Negative = the hand
// hides the object from the eye. Hand = the hand bone's world transform; A = the fingers' closing angles.
float AGripTestGameMode::EyeLineClear(const FVector& Eye, const FVector& Obj, const FTransform& Hand, const float A[5][3], float Swing) const
{
	const FVector Dir = (Obj - Eye).GetSafeNormal();
	const FVector End = Obj - Dir * 2.5f;
	float Best = 1e9f;
	auto Test = [&](const FVector& P, float Rr) { Best = FMath::Min(Best, FMath::PointDistToSegment(P, Eye, End) - Rr); };
	Test(Hand.GetLocation(), 3.f);
	Test(Hand.TransformPosition(GMcpLocal), GHand.PalmHalf + 1.f);
	for (int32 f = 0; f < 5; ++f)
	{
		FVector Pq[4]; GHand.FK(f, A[f], Pq, f == 0 ? Swing : 0.f);
		for (int32 j = 0; j < 4; ++j) Test(Hand.TransformPosition(Pq[j]), GHand.Fing[f].Radius[FMath::Min(j, 2)]);
	}
	return Best;
}

bool AGripTestGameMode::DesignPinch(float Gap, float AI[3], float AT[3], float& Sw, FVector& Mid, FVector& Line, const FVector* WantLine) const
{
	// A tip pinch: the index pad set (a few poses tried), the thumb pad solved (its base swing included) to face it across the
	// gap; the thumb must also stay clear of the index's own segments. Mid = between the pads, Line = index pad to thumb pad.
	TArray<FVector> Idx = { {15, 20, 15}, {25, 30, 20}, {35, 40, 25}, {45, 50, 30}, {55, 55, 35} };
	// a wider search of index poses: always (a hand whose thumb is shorter or sits further back, a MakeHuman one, misses
	// every one of the five fixed poses by 7 mm), and the only way to bring a pinch along a chosen line
	for (int32 a = 20; a <= 70; a += 10) for (int32 b = 0; b <= 60; b += 10) for (int32 c = 0; c <= 30; c += 15) Idx.Add(FVector(a, b, c));
	float BestMiss = 1e9f, BestScore = 1e9f;
	for (const FVector& I : Idx)
	{
		float Ai[3] = { float(I.X), float(I.Y), float(I.Z) };
		FVector Pi, Ni; GHand.Pad(1, Ai, Pi, Ni);
		float At[3] = { GHand.Fing[0].Relaxed[0], GHand.Fing[0].Relaxed[1], GHand.Fing[0].Relaxed[2] }; float S = 0.f;
		float Miss = GHand.ReachPad(0, Pi + Ni * Gap, -Ni, At, S);
		// the thumb's last two segments must not pass through the index's
		FVector Tp[4], Ip[4]; GHand.FK(0, At, Tp, S); GHand.FK(1, Ai, Ip);
		float Clear = 1e9f;
		for (int32 a = 1; a < 3; ++a) for (int32 b = 0; b < 3; ++b)
		{
			FVector Q1, Q2; FMath::SegmentDistToSegmentSafe(Tp[a], Tp[a + 1], Ip[b], Ip[b + 1], Q1, Q2);
			Clear = FMath::Min(Clear, FVector::Dist(Q1, Q2) - GHand.Fing[0].Radius[a] - GHand.Fing[1].Radius[b]);
		}
		if (Clear < -0.3f) Miss += -Clear;
		FVector Pt0, Nt0; GHand.Pad(0, At, Pt0, Nt0, S);
		// a reachable thumb first; among those, the line nearest the wanted way (the hand then tilts the rest, the elbow helps)
		const float Score = Miss + (WantLine ? 1.5f * (1.f - FVector::DotProduct((Pt0 - Pi).GetSafeNormal(), *WantLine)) : 0.f);
		if (Score < BestScore)
		{
			BestScore = Score; BestMiss = Miss; Sw = S;
			for (int32 j = 0; j < 3; ++j) { AI[j] = Ai[j]; AT[j] = At[j]; }
			FVector Pt, Nt; GHand.Pad(0, At, Pt, Nt, S);
			Mid = 0.5f * (Pi + Pt); Line = (Pt - Pi).GetSafeNormal();
		}
	}
	GLOG("GRIP_GRIP pinch design: gap %.2f cm, thumb pad off its target %.2f cm, line along the wanted way %.2f", Gap, BestMiss, WantLine ? FVector::DotProduct(Line, *WantLine) : 1.f);
	{
		FVector Pi, Ni, Pt, Nt; GHand.Pad(1, AI, Pi, Ni); GHand.Pad(0, AT, Pt, Nt, Sw);
		FVector Ip[4]; GHand.FK(1, AI, Ip);
		const FVector Ax = 0.5f * (Ip[2] + Ip[3]);                 // the index's last segment, its axis point
		GLOG("GRIP_DBG pinch: index pad faces palm %.2f, faces away from its own axis %.2f; thumb pad faces index pad %.2f; pads %.2f cm apart",
			FVector::DotProduct(Ni, GHand.Palm), FVector::DotProduct(Ni, (Pi - Ax).GetSafeNormal()), FVector::DotProduct(Nt, (Pi - Pt).GetSafeNormal()), FVector::Dist(Pi, Pt));
	}
	// up to 9 mm short is still a pinch: the pads then close the rest on the object itself (FGripHand::Touch)
	return BestMiss < 0.9f;
}

// The flat card picked up the way people do: the index and middle pads press on its top, slide it to the table's edge until
// it hangs over, the thumb comes up under the overhang (its base swing lets it oppose from below), then it is lifted.
void AGripTestGameMode::TickSlide(float t, float Dt, const FTransform& Hand, const FTransform& HandAnim)
{
	if (!GHand.bOk) return;
	const float Top = OTable.Z - R, Front = OTable.Y - 21.f;            // table top; its near edge (toward the character)
	const float s = Smooth((t - 2.0f) / 0.8f);
	const FVector Start(OTable.X, Front + GHalf.Y + 2.f, Top + GHalf.Z);   // 2 cm in from the near edge, long side along Y
	if (!bAttached) GBall->SetWorldLocationAndRotation(Start - FVector(0, 6.f * s, 0), FQuat::Identity);   // slid 6 cm: 4 cm over the edge
	const FVector Card = GBall->GetComponentLocation();
	auto Orient = [&](const FVector& Fd, const FVector& Pd)
	{
		const FVector A1 = GHand.Along, B1 = (GHand.Palm - FVector::DotProduct(GHand.Palm, A1) * A1).GetSafeNormal();
		const FVector A2 = Fd.GetSafeNormal(), B2 = (Pd - FVector::DotProduct(Pd, A2) * A2).GetSafeNormal();
		return FrameQ(A2, B2, FVector::CrossProduct(A2, B2)) * FrameQ(A1, B1, FVector::CrossProduct(A1, B1)).Inverse();
	};
	if (!bSlide0)
	{
		bSlide0 = true;
		// the press: index and middle a little bent, their pads facing down onto the card; the midpoint of the two pads
		const float Ip[3] = { 15, 25, 15 }, Mp[3] = { 17, 27, 16 };
		for (int32 j = 0; j < 3; ++j) { GPressI[j] = Ip[j]; GPressM[j] = Mp[j]; }
		FVector Pi, Ni, Pm, Nm; GHand.Pad(1, GPressI, Pi, Ni); GHand.Pad(2, GPressM, Pm, Nm);
		GPressMid = 0.5f * (Pi + Pm);
		GLOG("GRIP_GRIP slide: press pads %.1f cm apart", FVector::Dist(Pi, Pm));
		// the re-grip after the slide: a pinch across the card's thickness, designed like the ring's (index pad set, thumb pad
		// solved to face it from the other side)
		// The hand stays palm down (as it slid the card): the index pad on top, the thumb pad straight under it, the pinch line
		// along the palm's normal. (A tip pinch with the index on top and the thumb under, fingers forward, needs the palm
		// turned OUTWARD: a forearm rotation no one can make.)
		bCardPinch = DesignPinch(2.f * GHalf.Z + 0.05f, GPinchI, GPinchT, GPinchSw, GPinchMid, GPinchLine);
	}
	// the hand: palm down, fingers forward and a little down, the pads' midpoint just on the card (1 cm short of its middle);
	// once lifted, turned up (about the across-the-hand axis) to show the card
	const FQuat QPress = Orient(FVector(0, 0.94f, -0.34f), FVector(0, 0, -1));
	const float k = Smooth((t - 3.5f) / 1.3f);
	// showing it: the hand turns INWARD (the forearm supinates: the palm toward the face) and tips the card up
	const FQuat QShow = (FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(-50.f)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-25.f)) * QPress).GetNormalized();
	const FQuat Q = FQuat::Slerp(QPress, QShow, k).GetNormalized();
	FVector PadT = Card + FVector(0, -1.5f, GHalf.Z + 0.05f);          // after the slide this sits over the overhang
	FTransform HT(Q, PadT - Q.RotateVector(GPressMid));
	// the re-grip (2.8-3.3 s): the pinch's midpoint on the part hanging off the table, 1.2 cm in from the card's near edge, its
	// line straight down (index pad on top, thumb pad under); the fingers pointing forward
	FTransform HP = HT;
	if (bCardPinch)
	{
		const FVector Mid = bAttached ? HT.TransformPosition(GPressMid) : FVector(Card.X, Card.Y - GHalf.Y + 1.2f, Card.Z);
		// the pinch line on the vertical (index on top, thumb under). The hand may still turn about that line without moving the
		// pads: that turn is the ARM's choice (fingers straight forward would need the palm turned outward), made once, from the
		// press pose's turn, scored by ArmCost; the fingers also kept off the table under it
		// which pad goes on top is the arm's choice too (index on top: line down; thumb on top: line up)
		const FQuat Q0 = (FQuat::FindBetweenNormals(QPress.RotateVector(GPinchLine), FVector(0, 0, -GCardSign)) * QPress).GetNormalized();
		if (!bCardTurn && t >= 2.6f)                     // once the card hangs over the edge
		{
			bCardTurn = true;
			float BestC = 1e9f;
			GLOG("GRIP_GRIP card pinch line in the hand: thumb side %.2f, palm %.2f, along the fingers %.2f", FVector::DotProduct(GPinchLine, GHand.Thumb), FVector::DotProduct(GPinchLine, GHand.Palm), FVector::DotProduct(GPinchLine, GHand.Along));
			for (int32 k3 = 0; k3 < 48; ++k3)
			{
				const int32 k2 = (k3 % 24) - 12; const float Sg = k3 < 24 ? 1.f : -1.f;
				const FQuat Qs0 = (FQuat::FindBetweenNormals(QPress.RotateVector(GPinchLine), FVector(0, 0, -Sg)) * QPress).GetNormalized();
				const FQuat Qk = (FQuat(FVector::UpVector, FMath::DegreesToRadians(15.f * k2)) * Qs0).GetNormalized();
				const FVector W = Mid - Qk.RotateVector(GPinchMid);
				float Low = 1e9f;                                    // the tucked fingers' lowest skin
				for (int32 f = 2; f < 5; ++f)
				{
					FVector Pp[4]; GHand.FK(f, RTuck[f - 2], Pp);
					for (int32 j = 0; j < 4; ++j)
					{
						const FVector Pw = W + Qk.RotateVector(Pp[j]);
						if (Pw.Y > Front - 1.f) Low = FMath::Min(Low, Pw.Z - GHand.Fing[f].Radius[FMath::Min(j, 2)]);   // over the table only
					}
				}
				const float C = ArmCost(W, Qk, false) + 0.2f * FMath::Abs(15.f * k2) / 90.f + FMath::Max(0.f, Top + 0.3f - Low) * 3.f;
				if (C < BestC) { BestC = C; GCardTurn = 15.f * k2; GCardSign = Sg; }
			}
			{
				const FQuat Qs0 = (FQuat::FindBetweenNormals(QPress.RotateVector(GPinchLine), FVector(0, 0, -GCardSign)) * QPress).GetNormalized();
				const FQuat Qk = (FQuat(FVector::UpVector, FMath::DegreesToRadians(GCardTurn)) * Qs0).GetNormalized();
				FArmAngles Aa; float Ea = 0.f; ArmCost(Mid - Qk.RotateVector(GPinchMid), Qk, false, &Aa, &Ea);
				GLOG("GRIP_GRIP card re-grip: %s on top, hand turned %.0f deg about the pinch line (arm cost %.2f): pron %.0f flex %.0f dev %.0f elbow %.0f shoulder_back %.0f over %.0f (%s), elbow swing %.0f",
					GCardSign > 0.f ? TEXT("index") : TEXT("thumb"), GCardTurn, BestC, Aa.Pron, Aa.Flex, Aa.Dev, Aa.Elbow, Aa.ShoulderBack, Aa.Over, Aa.Worst, Ea);
			}
		}
		const FQuat Qp = (FQuat(FVector::UpVector, FMath::DegreesToRadians(GCardTurn)) * Q0).GetNormalized();
		HP = FTransform(Qp, Mid - Qp.RotateVector(GPinchMid));
		if (bAttached)
		{
			// lifted: the pinch carried to the display point and turned inward and up to show the card
			const FQuat Qs = FQuat::Slerp(Qp, (FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(-50.f)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-25.f)) * Qp).GetNormalized(), k).GetNormalized();
			const FVector M2 = FMath::Lerp(GSlideLift0, FVector(-14.f, 30.f, 128.f), k);
			HP = FTransform(Qs, M2 - Qs.RotateVector(GPinchMid));
		}
	}
	if (t < 1.0f) { GHand0 = HandAnim; HT = HandAnim; }
	else if (t < 2.0f)
	{
		const FVector Above = HT.GetLocation() + FVector(0, -3.f, 6.f);
		const float a = Smooth((t - 1.0f) / 0.7f), b = Smooth((t - 1.7f) / 0.3f);
		HT = FTransform(FQuat::Slerp(GHand0.GetRotation(), Q, Smooth((t - 1.0f) / 0.9f)), FMath::Lerp(FMath::Lerp(GHand0.GetLocation(), Above, a), HT.GetLocation(), b));
	}
	const float rg = Smooth((t - 2.8f) / 0.5f);
	if (bCardPinch && (t >= 2.8f || bAttached))
		HT = bAttached ? HP : FTransform(FQuat::Slerp(HT.GetRotation(), HP.GetRotation(), rg).GetNormalized(), FMath::Lerp(HT.GetLocation(), HP.GetLocation(), rg));
	// the elbow and the wrist, as for every grip: inside the arm's ranges (ArmLimits), turned about the pads so they stay on the card
	const FVector HTwant = HT.GetLocation();
	HT = LimitHand(HT, bCardPinch && t >= 2.8f ? GPinchMid : GPressMid, Dt);
	if ((GN % 15) == 5) GLOG("GRIP_SLIDE t=%.2f attached=%d pinch=%d wanted %s placed %s (lift from %s)", t, bAttached ? 1 : 0, bCardPinch ? 1 : 0, *HTwant.ToString(), *HT.GetLocation().ToString(), *GSlideLift0.ToString());
	GCR->SetControlTransform(TEXT("hand_ctl"), HT, EControlRigComponentSpace::WorldSpace);
	// the fingers
	const FGripShape Shape = ObjShape(Hand);
	const float TableZ = Top;
	const float pr = Smooth((t - 1.7f) / 0.3f), th = Smooth((t - 2.8f) / 0.5f);
	if (!bCardPinch && t >= 2.8f && !bThumbUnder)
	{
		// the thumb's pad directly under the index pad, across the card's thickness (a pinch through the overhang), facing up:
		// solved once, on the planned hand. The index pad is over the part hanging off the table, so nothing is in the way.
		bThumbUnder = true;
		// A card is stiff: the thumb need not be exactly under the index. It goes to whichever spot under the overhang it reaches
		// best (pad facing up, 0.5 mm under the card), the hand staying palm down as it slid the card.
		const FVector Cd = GBall->GetComponentLocation();
		const float Under = Cd.Z - GHalf.Z - 0.05f;
		float Miss = 1e9f;
		for (int32 ix = -2; ix <= 2; ++ix)
			for (int32 iy = 0; iy < 5; ++iy)
			{
				const FVector Tw(Cd.X + ix * 1.1f, Cd.Y - GHalf.Y + 0.4f + iy * 0.8f, Under);
				float Tt[3] = { GHand.Fing[0].Relaxed[0], GHand.Fing[0].Relaxed[1], GHand.Fing[0].Relaxed[2] }; float Ts = 0.f;
				const float M = GHand.ReachPad(0, HT.InverseTransformPosition(Tw), HT.InverseTransformVectorNoScale(FVector::UpVector), Tt, Ts);
				if (M < Miss) { Miss = M; for (int32 j = 0; j < 3; ++j) GThumbUnder[j] = Tt[j]; GThumbUnderSw = Ts; }
			}
		GLOG("GRIP_GRIP slide: thumb under the card, pad off its target %.2f cm (angles %.0f %.0f %.0f swing %.0f)", Miss, GThumbUnder[0], GThumbUnder[1], GThumbUnder[2], GThumbUnderSw);
	}
	for (int32 f = 0; f < 5; ++f)
	{
		const FGripFinger& G = GHand.Fing[f];
		float A[3]; float Sw = 0.f;
		for (int32 j = 0; j < 3; ++j)
		{
			if (bCardPinch)
			{
				if (f == 0) A[j] = FMath::Lerp(G.Relaxed[j], GPinchT[j], rg);
				else if (f == 1) A[j] = FMath::Lerp(FMath::Lerp(G.Relaxed[j], GPressI[j], pr), GPinchI[j], rg);
				else if (f == 2) A[j] = FMath::Lerp(G.Relaxed[j], GPressM[j], pr);
				else A[j] = FMath::Lerp(G.Relaxed[j], RTuck[f - 2][j], pr);
			}
			else if (f == 0) A[j] = FMath::Lerp(G.Relaxed[j], GThumbUnder[j], bThumbUnder ? th : 0.f);
			else if (f <= 2) A[j] = FMath::Lerp(G.Relaxed[j], f == 1 ? GPressI[j] : GPressM[j], pr);
			else A[j] = FMath::Lerp(G.Relaxed[j], RTuck[f - 2][j], pr);
		}
		if (f == 0) Sw = bCardPinch ? GPinchSw * rg : (bThumbUnder ? GThumbUnderSw * th : 0.f);
		if (f >= 2 && !(f == 2 && t < 2.8f)) GHand.Clear(f, A, &Shape, Hand, bAttached ? -1e9f : TableZ, 0.2f);
		else GHand.Free(f, A, &Shape, Hand, -1e9f, 0.05f, Sw);              // never inside the card
		if ((bCardPinch ? rg >= 0.999f && f <= 1 : bThumbUnder && th >= 0.999f && f == 0)) GHand.Touch(f, A, Shape, Hand, -1e9f, 0.03f, Sw);   // and never short of it
		GLastA[f][0] = A[0]; GLastA[f][1] = A[1]; GLastA[f][2] = A[2];
		FTransform Lc[3]; GHand.Locals(f, A, Lc, Sw);
		for (int32 j = 0; j < 3; ++j) GCR->SetControlTransform(*(G.Bone[j].ToString() + TEXT("_fk")), Lc[j], EControlRigComponentSpace::RigSpace);
	}
	// attach at contact: the thumb under it and a finger on top, or by 3.6 s
	// (once the re-grip has finished: grabbing mid-move locks in a hand that is still turning, and the pads then leave the card)
	if (!bAttached && ((t >= 3.3f && GLastTouch >= 2 && GLastThumbTouch) || t >= 3.6f))
	{
		bAttached = true; GAttachT = t; GSlideLift0 = HT.TransformPosition(bCardPinch ? GPinchMid : GPressMid);
		GBall->AttachToComponent(GSK, FAttachmentTransformRules::KeepWorldTransform, TEXT("hand_r"));
		GLOG("GRIP_GRIP slide: card attached at t=%.2f (touching %d, thumb %d)", t, GLastTouch, GLastThumbTouch ? 1 : 0);
	}
	float CutAt = 4.0f; FParse::Value(FCommandLine::Get(), TEXT("cutat="), CutAt);
	if (!bCut && t >= CutAt && GCamClose) { bCut = true; if (APlayerController* PC = GetWorld()->GetFirstPlayerController()) PC->SetViewTarget(GCamClose); }
	if (t >= QuitAt - 0.05f && GDispFrames > 0 && !bDone) { }
}

// A cricket bat held in both hands through a fast swing. The right hand (lower) follows the swing clip and carries the bat at a
// designed grip; the left hand (upper, 9 cm nearer the handle's end) is placed on the handle from the other side, from THIS
// frame's bat (never last frame's, which lags a fast swing). In both hands the handle runs across the palm, the pinky side toward
// the handle's end and the thumb side toward the blade, and the fingers close until they touch it.
void AGripTestGameMode::TickBat(float t, float Dt, const FTransform& Hand, const FTransform& HandAnim)
{
	if (!GHand.bOk || !GHandL.bOk) return;
	const float Rh = GHalf.X;
	auto Align = [](const FVector& T1, const FVector& P1, const FVector& T2, const FVector& P2)
	{
		const FVector B1 = (P1 - FVector::DotProduct(P1, T1) * T1).GetSafeNormal(), B2 = (P2 - FVector::DotProduct(P2, T2) * T2).GetSafeNormal();
		return FrameQ(T2, B2, FVector::CrossProduct(T2, B2)) * FrameQ(T1, B1, FVector::CrossProduct(T1, B1)).Inverse();
	};
	const FTransform HandL = GSK->GetSocketTransform(TEXT("hand_l"), RTS_World);
	if (!bBat0)
	{
		bBat0 = true;
		const FVector McpL = HandL.InverseTransformPosition(GSK->GetSocketLocation(TEXT("middle_01_l")));
		// the right hand on the bat's +Y side, palm facing -Y, thumb side toward the blade (-Z); the handle's axis at the palm's
		// skin + its radius, 55 % of the way from the wrist to the knuckles; 12 cm below the handle's top
		// a power grip lays the handle DIAGONALLY across the palm, from the little finger's base toward the index's base: tilted
		// ~28 deg toward the knuckles on the thumb side, so it clears the thumb's thick base (laid straight across, it ran into it)
		const float Tilt = FMath::DegreesToRadians(32.f);
		const FVector DiagR = (GHand.Thumb * FMath::Cos(Tilt) + GHand.Along * FMath::Sin(Tilt)).GetSafeNormal();
		const FQuat Rr = Align(DiagR, GHand.Palm, FVector(0, 0, -1), FVector(0, -1, 0));
		const FVector PalmR = GMcpLocal * 0.55f + GHand.Palm * (GHand.PalmHalf + Rh + 0.4f);
		GRightInBat = FTransform(Rr, FVector(0, 0, -12.f) - Rr.RotateVector(PalmR));
		// the left hand on the -Y side, palm facing +Y, 3 cm below the top (9 cm above the right hand)
		const FVector DiagL = (GHandL.Thumb * FMath::Cos(Tilt) + GHandL.Along * FMath::Sin(Tilt)).GetSafeNormal();
		const FQuat Rl = Align(DiagL, GHandL.Palm, FVector(0, 0, -1), FVector(0, 1, 0));
		const FVector PalmL = McpL * 0.55f + GHandL.Palm * (GHandL.PalmHalf + Rh + 0.4f);
		GLeftInBat = FTransform(Rl, FVector(0, 0, -3.f) - Rl.RotateVector(PalmL));
		// the fingers of both hands closed until they touch the handle, once (the bat never moves in the hands)
		FGripShape H; H.Kind = FGripShape::EKind::Cylinder; H.Half = FVector(Rh, 0.f, GHalf.Z);
		const FTransform BinR = GRightInBat.Inverse(), BinL = GLeftInBat.Inverse();
		for (int32 f = 0; f < 5; ++f)
		{
			H.Xf = FTransform(BinR.GetRotation(), BinR.TransformPosition(FVector(0, 0, -GHalf.Z)));
			GHand.Close(f, GHand.Fing[f].Open, H, FTransform::Identity, -1e9f, 0.03f, GBatR[f]);
			H.Xf = FTransform(BinL.GetRotation(), BinL.TransformPosition(FVector(0, 0, -GHalf.Z)));
			GHandL.Close(f, GHandL.Fing[f].Open, H, FTransform::Identity, -1e9f, 0.03f, GBatL[f]);
		}
		GLOG("GRIP_GRIP bat: right fingers %.0f/%.0f/%.0f %.0f/%.0f/%.0f, left %.0f/%.0f/%.0f %.0f/%.0f/%.0f (index, middle)", GBatR[1][0], GBatR[1][1], GBatR[1][2], GBatR[2][0], GBatR[2][1], GBatR[2][2], GBatL[1][0], GBatL[1][1], GBatL[1][2], GBatL[2][0], GBatL[2][1], GBatL[2][2]);
	}
	const float W = Smooth((t - 0.05f) / 0.4f);
	GCR->SetControlFloat(TEXT("rig_weight_l"), W);
	// The swing, as the bat's own path (its handle's top and the way it points, in the character's frame; the character faces +Y):
	// stance at the right hip, backlift behind the right shoulder, a fast downswing (0.4 s) to the hit in front, follow-through
	// over the left shoulder. Both hands are placed on the bat every frame.
	// The keys are laid out from the character's own shoulders, in its body frame (Fw forward, Rt to its right, Up), as the
	// point between the two hands on the handle and the way the blade points: every key within both arms' reach and in front
	// of the chest. (Fixed world points put the stance inside the torso and the backlift out of reach.)
	FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
	if (GBatMid0.IsZero()) GBatMid0 = 0.5f * (GSK->GetSocketLocation(TEXT("upperarm_r")) + GSK->GetSocketLocation(TEXT("upperarm_l"))) - Pv;
	const FVector M = Pv + GBatMid0;
	struct FKey { float T; FVector P; FVector D; };   // P: (forward, right, up) from the shoulders' midpoint; D: the blade, same axes
	static const FKey Keys[] = {
		// SIDE-ON: the chest faces forward, the bowler is to the character's LEFT (its front shoulder); the ball is hit to the left
		{ 1.0f, FVector(36.f, -6.f, -38.f), FVector(-0.1f, 0.55f, -0.8f) },   // stance: hands by the front (left) thigh, the bat angled down to the back (right) foot
		{ 1.8f, FVector(24.f, 18.f, -8.f),  FVector(-0.35f, 0.45f, 0.8f) },   // backlift: hands up by the right shoulder, blade up and back
		{ 2.0f, FVector(36.f, 14.f, -22.f), FVector(-0.1f, 0.35f, -0.9f) },   // downswing: the hands drop down the RIGHT side first, the bat coming down behind them
		{ 2.2f, FVector(40.f, -8.f, -32.f), FVector(0.1f, -0.15f, -1.f) },    // the hit (a straight drive): hands in front of the front thigh, bat vertical under them
		{ 2.8f, FVector(26.f, -14.f, 4.f),  FVector(-0.35f, -0.2f, 0.9f) } }; // follow-through: hands up in front of the left shoulder, the bat up behind them
	auto W3 = [&](const FVector& V) { return Fw * V.X + Rt * V.Y + Up * V.Z; };
	FVector GripP = W3(Keys[0].P), BD = W3(Keys[0].D).GetSafeNormal();
	for (int32 k = 0; k + 1 < UE_ARRAY_COUNT(Keys); ++k)
		if (t >= Keys[k].T)
		{
			const float u = Smooth((t - Keys[k].T) / (Keys[k + 1].T - Keys[k].T));
			GripP = FMath::Lerp(W3(Keys[k].P), W3(Keys[k + 1].P), u);
			const FVector Da = W3(Keys[k].D).GetSafeNormal(), Db = W3(Keys[k + 1].D).GetSafeNormal();
			BD = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Da, Db), u).RotateVector(Da);
		}
	// the handle's top: 7.5 cm above the point between the hands (they hold 3 and 12 cm below the top)
	FVector BP = M + GripP - BD * 7.5f;
	// the path turns with the torso (the keys are in the stance's frame): about the pelvis's up axis
	{
		const FQuat Tq(Up, FMath::DegreesToRadians(BatTorsoYaw(t)));
		const FVector Pp(Pv.X, Pv.Y, BP.Z);
		BP = Pp + Tq.RotateVector(BP - Pp); BD = Tq.RotateVector(BD);
	}
	// The bat's frame: local +Z toward the handle's top (= -BD), its direction allowed to lean up to 30 deg from the key's. A hand
	// closed round a cylinder can sit anywhere ROUND it and the grip stays exactly as good (the fingers close the same way), so
	// where each hand sits round the handle is that hand's own free choice: each picked by its own arm's comfort (ArmCost), the
	// lean by both. (Locking both hands to fixed sides of the handle made one arm reach round the other: crossed forearms.)
	// Once the bat is in the hands, moving a hand round the handle costs a lot: a batsman does not re-grip mid-swing.
	const FVector Bd0 = BD.GetSafeNormal();
	const FVector Ta = FVector::CrossProduct(Bd0, Up).GetSafeNormal().IsNearlyZero() ? Fw : FVector::CrossProduct(Bd0, Up).GetSafeNormal();
	const FVector Tb = FVector::CrossProduct(Bd0, Ta).GetSafeNormal();
	auto Wrap = [](const FTransform& HinB, float Deg) { return HinB * FTransform(FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(Deg))); };
	const float Hold = bAttached ? 1.5f : 0.15f;          // per 90 deg of moving a hand round the handle
	float BestC = 1e9f; FQuat BestAdj = FQuat::Identity; float BestWr = GWrapR, BestWl = GWrapL;
	for (int32 ia = -2; ia <= 2; ++ia)
		for (int32 ib = -2; ib <= 2; ++ib)
		{
			const FQuat Adj = (FQuat(Ta, FMath::DegreesToRadians(20.f * ia)) * FQuat(Tb, FMath::DegreesToRadians(20.f * ib))).GetNormalized();
			const FVector Zc = -Adj.RotateVector(Bd0);
			FVector Y0 = Fw - FVector::DotProduct(Fw, Zc) * Zc; if (Y0.SizeSquared() < 1e-4f) Y0 = Rt; Y0.Normalize();
			const FTransform Bt(FrameQ(FVector::CrossProduct(Y0, Zc), Y0, Zc), BP);
			float Cr = 1e9f, Cl = 1e9f, Wr = 0.f, Wl = 0.f;
			for (int32 k = -6; k < 6; ++k)
			{
				const float Wd = 30.f * k;
				const FTransform Hr = Wrap(GRightInBat, Wd) * Bt, Hl = Wrap(GLeftInBat, Wd) * Bt;
				const float A = ArmCost(Hr.GetLocation(), Hr.GetRotation(), false) + Hold * FMath::Abs(FMath::UnwindDegrees(Wd - GWrapR)) / 90.f;
				const float B = ArmCost(Hl.GetLocation(), Hl.GetRotation(), true) + Hold * FMath::Abs(FMath::UnwindDegrees(Wd - GWrapL)) / 90.f;
				if (A < Cr) { Cr = A; Wr = Wd; }
				if (B < Cl) { Cl = B; Wl = Wd; }
			}
			const float C = Cr + Cl + 0.6f * (FMath::Square(ia) + FMath::Square(ib));     // the swing stays near its keys
			if (C < BestC) { BestC = C; BestAdj = Adj; BestWr = Wr; BestWl = Wl; }
		}
	if (!bBatRoll0) { bBatRoll0 = true; GWrapR = BestWr; GWrapL = BestWl; GBatAdj = BestAdj; }
	const float Ease = bAttached ? 3.f : 10.f;
	GWrapR = FMath::FInterpTo(GWrapR, GWrapR + FMath::UnwindDegrees(BestWr - GWrapR), Dt, Ease);
	GWrapL = FMath::FInterpTo(GWrapL, GWrapL + FMath::UnwindDegrees(BestWl - GWrapL), Dt, Ease);
	GBatAdj = FQuat::Slerp(GBatAdj, BestAdj, FMath::Clamp(Dt * 10.f, 0.f, 1.f)).GetNormalized();
	const FVector Zb = -GBatAdj.RotateVector(Bd0);
	FVector Yb0 = Fw - FVector::DotProduct(Fw, Zb) * Zb; if (Yb0.SizeSquared() < 1e-4f) Yb0 = Rt; Yb0.Normalize();
	const FVector Yb = Yb0;
	const FTransform BatPath(FrameQ(FVector::CrossProduct(Yb, Zb), Yb, Zb), BP);
	const FTransform RinB = Wrap(GRightInBat, GWrapR), LinB = Wrap(GLeftInBat, GWrapL);
	GBatRoll = GWrapR;
	if ((GN % 15) == 3)
	{
		const FVector Yd = Yb0;
		const FTransform Bd(FrameQ(FVector::CrossProduct(Yd, Zb), Yd, Zb), BP);
		const FTransform Hr = RinB * Bd, Hl = LinB * Bd;
		FArmAngles Ar, Al; const float Cr = ArmCost(Hr.GetLocation(), Hr.GetRotation(), false, &Ar), Cl = ArmCost(Hl.GetLocation(), Hl.GetRotation(), true, &Al);
		GLOG("GRIP_BATPLAN t=%.2f torso %.0f deg, right hand round the handle %.0f deg (left %.0f); right %.1f (pron %.0f flex %.0f dev %.0f elbow %.0f %s) left %.1f (pron %.0f flex %.0f dev %.0f elbow %.0f %s)", t, BatTorsoYaw(t), GWrapR, GWrapL,
			Cr, Ar.Pron, Ar.Flex, Ar.Dev, Ar.Elbow, Ar.Worst, Cl, Al.Pron, Al.Flex, Al.Dev, Al.Elbow, Al.Worst);
	}
	// the right hand carries the bat: its goal kept inside the arm's ranges, and the bat wherever that hand then holds it
	// Two hands on one bat are a closed chain: the right hand places the bat inside its arm's ranges, the left arm's own ranges
	// may move the left hand, the bat then follows the left hand and the right hand is checked again, until both agree (the
	// springs advance once per frame: Dt only on the first pass)
	FTransform Bat = BatPath, HTR;
	for (int32 it = 0; it < 4; ++it)
	{
		HTR = LimitHand(RinB * Bat, RinB.Inverse().GetLocation(), it == 0 ? Dt : 0.f);
		Bat = RinB.Inverse() * HTR;
		const FTransform Lw = LinB * Bat;
		const FTransform Ll = LimitHand(Lw, LinB.Inverse().GetLocation(), it == 0 ? Dt : 0.f, true);
		if (FVector::Dist(Ll.GetLocation(), Lw.GetLocation()) < 0.3f && Ll.GetRotation().AngularDistance(Lw.GetRotation()) < 0.02f) break;
		// the bat between the two: halfway toward where the left hand can hold it
		const FTransform FromL = LinB.Inverse() * Ll;
		Bat = FTransform(FQuat::Slerp(Bat.GetRotation(), FromL.GetRotation(), 0.5f).GetNormalized(), FMath::Lerp(Bat.GetLocation(), FromL.GetLocation(), 0.5f));
	}
	const FTransform BatW = Bat;
	GCR->SetControlTransform(TEXT("hand_ctl"), HTR, EControlRigComponentSpace::WorldSpace);
	if (!bAttached)
	{
		GBall->SetWorldLocationAndRotation(BatW.GetLocation(), BatW.GetRotation());
		if (t > 0.5f)
		{
			// a tool already in the hand is attached at its DESIGNED place in the hand (not where it happens to be, which locks in
			// any offset the hand still had)
			bAttached = true; GAttachT = t;
			GBall->AttachToComponent(GSK, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_r"));
		}
	}
	if (bAttached)
	{
		// carried by the right hand at its (slowly changing) place round the handle
		const FTransform BinR = RinB.Inverse();
		GBall->SetRelativeLocationAndRotation(BinR.GetLocation(), BinR.GetRotation());
	}
	// the left hand on the bat, through the same arm limits and comfort-scored elbow as the right
	const FTransform HTL = LimitHand(LinB * BatW, LinB.Inverse().GetLocation(), 0.f, true);
	GCR->SetControlTransform(TEXT("hand_l_ctl"), HTL, EControlRigComponentSpace::WorldSpace);
	// the fingers: closed on the handle (eased in), both hands
	const float c = Smooth((t - 0.2f) / 0.4f);
	for (int32 f = 0; f < 5; ++f)
	{
		float Ar[3], Al[3];
		for (int32 j = 0; j < 3; ++j) { Ar[j] = FMath::Lerp(GHand.Fing[f].Relaxed[j], GBatR[f][j], c); Al[j] = FMath::Lerp(GHandL.Fing[f].Relaxed[j], GBatL[f][j], c); }
		FTransform Lr[3], Ll[3]; GHand.Locals(f, Ar, Lr); GHandL.Locals(f, Al, Ll);
		for (int32 j = 0; j < 3; ++j)
		{
			GCR->SetControlTransform(*(GHand.Fing[f].Bone[j].ToString() + TEXT("_fk")), Lr[j], EControlRigComponentSpace::RigSpace);
			GCR->SetControlTransform(*(GHandL.Fing[f].Bone[j].ToString() + TEXT("_fk")), Ll[j], EControlRigComponentSpace::RigSpace);
		}
	}
	// measured on the drawn left hand (the right hand is measured by the shared block): its fingers against the handle, how far
	// the drawn hand is from where it was asked to be (its slip along the bat), and its arm against the torso
	if (t > 0.7f)
	{
		FGripShape H; H.Kind = FGripShape::EKind::Cylinder; H.Half = FVector(Rh, 0.f, GHalf.Z);
		H.Xf = FTransform(GBall->GetComponentQuat(), GBall->GetComponentLocation() + GBall->GetComponentQuat().RotateVector(FVector(0, 0, -GHalf.Z))).GetRelativeTransform(HandL);
		float Pen = 0.f; int32 Touch = 0;
		for (int32 f = 0; f < 5; ++f)
		{
			const FGripFinger& G = GHandL.Fing[f];
			FVector Pq[4]; for (int32 j = 0; j < 3; ++j) Pq[j] = HandL.InverseTransformPosition(GSK->GetSocketLocation(G.Bone[j]));
			Pq[3] = HandL.InverseTransformPosition(GSK->GetSocketLocation(G.Tip));
			FTransform Xd[3]; for (int32 j = 0; j < 3; ++j) Xd[j] = GSK->GetSocketTransform(G.Bone[j], RTS_World).GetRelativeTransform(HandL);
			float Pc, Sc = 1e9f, Tc; GHandL.Clearance(f, Pq, &H, HandL, -1e9f, Pc, &Sc, &Tc, Xd);
			Pen = FMath::Max(Pen, -Sc); if (Sc < 0.1f) ++Touch;
		}
		const float Slip = FVector::Dist(HandL.GetLocation(), GLastHTL.GetLocation());
		GBatPenL = FMath::Max(GBatPenL, Pen); GBatSlipMax = FMath::Max(GBatSlipMax, Slip); GBatTouchL += Touch; ++GBatFrames;
		const float ReachR = FVector::Dist(Hand.GetLocation(), GLastHTR.GetLocation());
		GBatReachR = FMath::Max(GBatReachR, ReachR);
		if ((GN % 15) == 0) GLOG("GRIP_BAT t=%.2f left hand: fingers into the handle %.2f cm, touching %d, off its place on the handle %.2f cm; right hand off its target %.2f cm", t, Pen, Touch, Slip, ReachR);
	}
	GLastHTL = LinB * BatW; GLastHTR = HTR;
	if (t >= QuitAt - 0.05f && !bBatDone && GBatFrames > 0)
	{
		bBatDone = true;
		GLOG("GRIP_BATRESULT left_fingers_into_handle_max_cm=%.2f left_touching_mean=%.1f left_hand_off_handle_max_cm=%.2f right_hand_off_target_max_cm=%.2f", GBatPenL, float(GBatTouchL) / GBatFrames, GBatSlipMax, GBatReachR);
	}
}

FTransform AGripTestGameMode::HandFromGrip(const FVector& O, const FVector& L, const FVector& P, const FVector& F) const
{
	// the hand turned so its measured thumb side, palm and finger axes line up with the grip's L, P and F
	const FQuat HQ = FrameQ(L, P, F) * GHandLocal.Inverse();
	// the middle knuckle: behind the ball, the palm clear of it (-palmgap= cm off the palm, -mcpf= cm back along the fingers)
	// The knuckles' skin must clear the object even with the fingers open: the gap is the thickest knuckle segment's measured
	// thickness plus a few mm (a fixed 1.6 cm put a 1.9 cm-thick middle knuckle inside the ball before any finger moved).
	float Gap = 1.6f, Back = 0.8f;
	for (const TCHAR* K : { TEXT("index_01_r"), TEXT("middle_01_r"), TEXT("ring_01_r") })
		if (const float* Rk = GRadii.Find(FName(K))) Gap = FMath::Max(Gap, *Rk + 0.4f);
	FParse::Value(FCommandLine::Get(), TEXT("palmgap="), Gap); FParse::Value(FCommandLine::Get(), TEXT("mcpf="), Back);
	if (GObj == TEXT("ring") && GHand.bOk && bPinch)
	{
		const FVector A1 = GPinchLine, B1 = (GHand.Along - FVector::DotProduct(GHand.Along, A1) * A1).GetSafeNormal();
		// The pads are fixed on the pinch line; the hand may still turn about that line without moving them. Choose that turn:
		// the fingers along the forearm's way (a straight wrist) unless that puts the tucked fingers into the counter, and close
		// to last frame's turn so the hand never flips between choices.
		// the forearm's way: from where the elbow is (last frame's pole solve), else from the shoulder
		const FVector Fa = (O - (GElbow.IsZero() ? GSK->GetSocketLocation(TEXT("upperarm_r")) : GElbow)).GetSafeNormal();
		const FVector A2 = L, B0 = (Fa - FVector::DotProduct(Fa, A2) * A2).GetSafeNormal(), C0 = FVector::CrossProduct(A2, B0);
		const float Top = OTable.Z - R + 3.f;                       // the ring box's top: the surface under the hand at the grab
		const bool bNearTable = O.Z < Top + 15.f;
		// first person: where the eye is, so the hand can be kept out of its line to the object while showing it
		FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
		const FVector Eye = GSK->GetSocketLocation(TEXT("Head")) + Fw * 11.f + Up * 6.f;
		float BestScore = -1e9f, BestTh = 0.f; FQuat BestQ = FQuat::Identity;
		for (int32 k = -9; k <= 9; ++k)
		{
			const float Th = 10.f * k, Tr = FMath::DegreesToRadians(Th);
			const FVector B2 = B0 * FMath::Cos(Tr) + C0 * FMath::Sin(Tr);
			const FQuat Q = FrameQ(A2, B2, FVector::CrossProduct(A2, B2)) * FrameQ(A1, B1, FVector::CrossProduct(A1, B1)).Inverse();
			const FVector Pos0 = O - Q.RotateVector(GPinchMid);
			const float Bend = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Q.RotateVector(GHand.Along), Fa), -1.f, 1.f)));
			// what the forearm and wrist would need for this turn (with the elbow where it is now): never past a joint's range
			float Score = -FMath::Abs(Th - GPinchRoll) / 60.f;
			{
				FVector Pv2, Nk2, Up2, Fw2, Rt2; BodyFrame(Pv2, Nk2, Up2, Fw2, Rt2);
				const FVector Sh2 = GSK->GetSocketLocation(TEXT("upperarm_r"));
				Score -= ArmLimits::Comfort(ArmLimits::Measure(Sh2, ElbowFor(Pos0, GPoleAng), Pos0, Q, GHand.Thumb, GHand.Along, 1.f, Fw2));
			}
			if (bNearTable)
			{
				float Low = 1e9f;
				for (int32 f = 2; f < 5; ++f)      // the fingers kept out of the way
				{
					FVector Pp[4]; GHand.FK(f, RTuck[f - 2], Pp);
					for (int32 j = 0; j < 4; ++j) Low = FMath::Min(Low, (Pos0 + Q.RotateVector(Pp[j])).Z - GHand.Fing[f].Radius[FMath::Min(j, 2)]);
				}
				Score -= FMath::Max(0.f, Top + 0.3f - Low) * 2.f;
			}
			else
			{
				// showing it: the eye's line to the object must clear the whole hand (every joint at its thickness), 1 cm to spare
				float Ap[5][3];
				for (int32 j = 0; j < 3; ++j) { Ap[0][j] = GPinchT[j]; Ap[1][j] = GPinchI[j]; for (int32 f = 2; f < 5; ++f) Ap[f][j] = RTuck[f - 2][j]; }
				const float Cl = EyeLineClear(Eye, O, FTransform(Q, Pos0), Ap, GPinchSw);
				Score -= FMath::Max(0.f, 1.f - Cl) * 1.5f;
			}
			if (Score > BestScore) { BestScore = Score; BestQ = Q; BestTh = Th; }
		}
		GPinchRoll = BestTh;
		return FTransform(BestQ, O - BestQ.RotateVector(GPinchMid));
	}
	if (GObj == TEXT("card") && GHand.bOk)
	{
		// the pinch point on the index: the middle of its middle segment, on its thumb side (its measured thickness out), in the
		// hooked pose; placed 0.3 mm under the card at the grip point
		FVector Ip[4]; GHand.FK(1, GHook, Ip);
		const FVector Side = 0.5f * (Ip[1] + Ip[2]) + GHand.Thumb * GHand.Fing[1].Radius[1];
		const FVector Target = O - L * (GHalf.Z + 0.03f);
		return FTransform(HQ, Target - HQ.RotateVector(Side));
	}
	const FVector Mcp = O - P * (ObjExtent(P) + Gap) - F * Back;
	return FTransform(HQ, Mcp - HQ.RotateVector(GMcpLocal));
}

void AGripTestGameMode::BuildGrip()
{
	UWorld* W = GetWorld();
	FParse::Value(FCommandLine::Get(), TEXT("gripmode="), GripMode);
	FParse::Value(FCommandLine::Get(), TEXT("object="), GObj);
	if (GObj == TEXT("box")) GHalf = FVector(5.f, 3.5f, 2.5f);          // a 10 x 7 x 5 cm box
	else if (GObj == TEXT("card")) GHalf = FVector(2.7f, 4.25f, 0.04f);   // a 5.4 x 8.5 cm card, 0.8 mm thick
	else if (GObj == TEXT("ring")) GHalf = FVector(0.95f, 0.15f, 0.f);    // band centre radius 0.95 cm, 3 mm band
	else if (GObj == TEXT("slide")) GHalf = FVector(2.7f, 4.25f, 0.04f);  // a card flat on the table, picked up the way people do
	else if (GObj == TEXT("bat")) GHalf = FVector(1.6f, 0.f, 14.f);       // a cricket bat's handle: 1.6 cm radius, 28 cm long
	else { GObj = TEXT("ball"); GHalf = FVector(R); }
	GLOG("GRIP_GRIP object=%s half=%s", *GObj, *GHalf.ToString());
	if (GripMode.IsEmpty()) GripMode = TEXT("B");
	// -char=<Name>: a second bench body (Tools/blender/prep_char.py + Tools/ue/import_char.py + build_grip_rigs.py with
	// GRIP_SKM=/Game/GripTest/<Name>/<Name> GRIP_RIG_DIR=/Game/GripTest/Rigs<Name>; radii in RawAssets/radii_<name>.txt)
	FString CharSel;
	FParse::Value(FCommandLine::Get(), TEXT("-char="), CharSel);
	const bool bOtherChar = !CharSel.IsEmpty() && CharSel != TEXT("Character");
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, bOtherChar ? *FString::Printf(TEXT("/Game/GripTest/%s/%s.%s"), *CharSel, *CharSel, *CharSel) : TEXT("/Game/GripTest/Character/Character.Character"));
	GStand = LoadObject<UAnimSequence>(nullptr, bOtherChar ? *FString::Printf(TEXT("/Game/GripTest/%s/%sStand.%sStand"), *CharSel, *CharSel, *CharSel) : TEXT("/Game/GripTest/Character/CharStand.CharStand"));
	if (!GStand && bOtherChar) GStand = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/GripTest/%s/%s_Anim.%s_Anim"), *CharSel, *CharSel, *CharSel));
	GLOG("GRIP_GRIP character=%s", bOtherChar ? *CharSel : TEXT("Character (UAL mannequin)"));
	GStandGrip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/GripTest/Character/CharStandGrip.CharStandGrip"));
	UStaticMesh* BallMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/GripTest/Ball/Ball.Ball"));
	UStaticMesh* RingMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/GripTest/Ring/Ring.Ring"));
	UStaticMesh* BatMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/GripTest/Bat/Bat.Bat"));
	if (GObj == TEXT("bat"))
	{
		// the batting stance idles with the sword-idle clip, then swings with the sword swing
		GSwing = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/GripTest/Character/CharSwing.CharSwing"));
		// (the plain standing idle: the sword idle already holds the arm 9 cm inside the torso, and the arms are solved anyway)
		GLOG("GRIP_GRIP bat: swing clip %d, bat mesh %d", GSwing ? 1 : 0, BatMesh ? 1 : 0);
	}
	const FString RigPath = FString::Printf(TEXT("/Game/GripTest/Rigs%s/CR_Grip%s.CR_Grip%s_C"), bOtherChar ? *CharSel : TEXT(""), *GripMode, *GripMode);
	UClass* Rig = LoadClass<UControlRig>(nullptr, *RigPath);
	GLOG("GRIP_GRIP mode=%s mesh=%d stand=%d standgrip=%d ball=%d rig=%d", *GripMode, Mesh ? 1 : 0, GStand ? 1 : 0, GStandGrip ? 1 : 0, BallMesh ? 1 : 0, Rig ? 1 : 0);
	if (!Mesh || !GStand || !BallMesh || !Rig) { GLOG("GRIP_PROBLEM grip assets missing"); return; }
	// the real thickness of the fingers, palm, arms and torso (cm), measured from the skinned mesh by measure_radii.py
	{
		TArray<FString> Rl;
		if (FFileHelper::LoadFileToStringArray(Rl, *(FPaths::ProjectDir() / (bOtherChar ? FString::Printf(TEXT("RawAssets/radii_%s.txt"), *CharSel.ToLower()) : FString(TEXT("RawAssets/radii.txt"))))))
			for (const FString& Ln : Rl)
			{
				TArray<FString> Tk; Ln.ParseIntoArray(Tk, TEXT(" "));
				if (Tk.Num() == 5 && Tk[0] == TEXT("skin")) GSkin.FindOrAdd(FName(*Tk[1])).Add(FVector(FCString::Atof(*Tk[2]), FCString::Atof(*Tk[3]), FCString::Atof(*Tk[4])));
				else if (Tk.Num() == 2) GRadii.Add(FName(*Tk[0]), FCString::Atof(*Tk[1]));
			}
			GLOG("GRIP_GRIP finger skin: %d bones with measured skin points", GSkin.Num());
		if (GRadii.Num() == 0) GLOG("GRIP_PROBLEM no radii.txt: finger thickness falls back to 1 cm (run measure_radii.py)");
	}

	// two copies of the character: a hidden one plays the clip and is the rig input; the visible one takes the rig output
	// (one component cannot be both input and output of a Control Rig Component)
	auto MakeSK = [&](bool bVisible)
	{
		ASkeletalMeshActor* SA = W->SpawnActor<ASkeletalMeshActor>(FVector::ZeroVector, FRotator::ZeroRotator);
		USkeletalMeshComponent* S = SA->GetSkeletalMeshComponent();
		S->SetMobility(EComponentMobility::Movable);
		S->SetSkeletalMesh(Mesh);
		S->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		S->PlayAnimation(GStand, true);
		S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		S->bEnableUpdateRateOptimizations = false;
		S->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		if (!bVisible) SA->SetActorHiddenInGame(true);
		return S;
	};
	GSrc = MakeSK(false);
	GSK = MakeSK(true);
	// the visible copy only shows the rig output: it must not evaluate an animation of its own after the rig has written
	GSK->Stop();         // the rig component installs its own anim instance on the output mesh, which must keep ticking
	AActor* A = GSK->GetOwner();
	// the imported glTF materials have no texture inputs: each slot gets our character master with its texture
	if (!bOtherChar)
	{
		UMaterialInterface* Char = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/GripTest/Materials/M_Char.M_Char"));
		UMaterialInterface* CharM = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/GripTest/Materials/M_CharMasked.M_CharMasked"));
		struct FSlot { const TCHAR* Tex; bool bMasked; float Rough; };
		const FSlot Slots[] = { {TEXT("young_lightskinned_male_diffuse3"), false, 0.55f}, {TEXT("eyebrow001"), true, 0.8f}, {TEXT("eyelashes01"), true, 0.8f},
			{TEXT("brown_eye"), false, 0.15f}, {TEXT("male_casualsuit06_diffuse"), false, 0.85f}, {TEXT("shoes02_diffuse"), false, 0.6f},
			{TEXT("short02_diffuse"), true, 0.7f}, {TEXT("teeth"), false, 0.3f}, {TEXT("tongue01_diffuse"), false, 0.4f} };
		for (int32 i = 0; i < UE_ARRAY_COUNT(Slots) && i < GSK->GetNumMaterials(); ++i)
		{
			UTexture* Tx = LoadObject<UTexture>(nullptr, *FString::Printf(TEXT("/Game/GripTest/Character/%s.%s"), Slots[i].Tex, Slots[i].Tex));
			UMaterialInterface* Base = Slots[i].bMasked ? CharM : Char;
			if (!Tx || !Base) { GLOG("GRIP_PROBLEM grip material slot %d", i); continue; }
			UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(Base, A);
			D->SetTextureParameterValue(TEXT("BaseTex"), Tx);
			D->SetVectorParameterValue(TEXT("BaseTint"), FLinearColor::White);
			D->SetScalarParameterValue(TEXT("Roughness"), Slots[i].Rough);
			D->SetScalarParameterValue(TEXT("DetailAmt"), 0.f);
			D->SetScalarParameterValue(TEXT("Rim"), 0.f);
			D->SetScalarParameterValue(TEXT("Wet"), 0.f);
			D->SetVectorParameterValue(TEXT("Emit"), FLinearColor::Black);
			D->SetScalarParameterValue(TEXT("Specular"), 0.35f);
			GSK->SetMaterial(i, D);
		}
	}

	GCR = NewObject<UControlRigComponent>(A, TEXT("GripRig"));
	GCR->SetControlRigClass(Rig);
	GCR->RegisterComponent();
	A->AddInstanceComponent(GCR);
	GCR->AddMappedCompleteSkeletalMesh(GSrc, EControlRigComponentMapDirection::Input);
	GCR->AddMappedCompleteSkeletalMesh(GSK, EControlRigComponentMapDirection::Output);
	GCR->Initialize();

	// the table and the ball
	if (GObj != TEXT("bat"))            // (no table in the batting test: the bat swings where it stood)
		SpawnMesh(CubeMesh, FVector(OTable.X, OTable.Y, (OTable.Z - R) * 0.5f), FRotator::ZeroRotator, FVector(0.42f, 0.42f, (OTable.Z - R) / 100.f), nullptr, false);
	AStaticMeshActor* BA = W->SpawnActor<AStaticMeshActor>(OTable, FRotator::ZeroRotator);
	GBall = BA->GetStaticMeshComponent();
	GBall->SetMobility(EComponentMobility::Movable);
	GBall->SetStaticMesh(GObj == TEXT("ball") ? BallMesh : GObj == TEXT("ring") ? RingMesh : GObj == TEXT("bat") ? BatMesh : CubeMesh.Get());
	if (GObj != TEXT("ball") && GObj != TEXT("ring") && GObj != TEXT("bat")) GBall->SetWorldScale3D(GHalf / 50.f);         // the engine cube is 100 cm
	GBall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FVector O, L, P, F; GripFrame(0.f, O, L, P, F);
	if (GObj == TEXT("ring"))
	{
		// a ring box (4 x 4 x 3 cm) on the counter; the ring stands in its slot, its top 1.4 cm above the box
		const FVector BoxC(-22.f, 33.f, OTable.Z - R + 1.5f);           // a normal counter reach, ~20 cm in front of the chest
		SpawnMesh(CubeMesh, BoxC, FRotator::ZeroRotator, FVector(0.04f, 0.04f, 0.03f), nullptr, true);
		GRingRest = FVector(BoxC.X, BoxC.Y, OTable.Z - R + 3.f + GHalf.X + GHalf.Y);     // standing on the box, in a groove
		// presented the way a ring box presents it: its face toward the person (its axis, local X, pointing at the character)
		GBall->SetWorldLocationAndRotation(GRingRest, RingFacing());
		GLOG("GRIP_GRIP ring box at %s, ring centre %s", *BoxC.ToString(), *GRingRest.ToString());
		if (RingMesh) GLOG("GRIP_GRIP ring mesh extent (half, cm) %s, centre offset %s", *RingMesh->GetBounds().BoxExtent.ToString(), *RingMesh->GetBounds().Origin.ToString());
	}
	else if (GObj == TEXT("ball")) GBall->SetWorldLocationAndRotation(O, FrameQ(-P, L, F));
	else if (GObj == TEXT("card"))
	{
		// the ledge: an 8 x 6 x 4 cm block under the card's far part; the card hangs 3.75 cm over its near edge
		const FVector Ledge(OTable.X + 3.3f, OTable.Y, OTable.Z - R + 2.f);      // 6 x 8 x 4 cm; its -X face 3 cm in from the card's -X edge
		SpawnMesh(CubeMesh, Ledge, FRotator::ZeroRotator, FVector(0.06f, 0.08f, 0.04f), nullptr, true);
		GBall->SetWorldLocationAndRotation(FVector(OTable.X, OTable.Y, OTable.Z - R + 4.f + GHalf.Z), FQuat::Identity);
		GLOG("GRIP_GRIP ledge at %s (half 3 4 2)", *Ledge.ToString());
	}
	else GBall->SetWorldLocationAndRotation(O, FQuat::Identity);              // a box lies flat

	BuildStage(FVector(-150.f, 175.f, 150.f), FVector(-14.f, 22.f, 108.f), 38.f);
	if (APlayerController* PC = W->GetFirstPlayerController())
	{
		if (ACameraActor* C = Cast<ACameraActor>(PC->GetViewTarget())) GCamWide = C;
	}
	FString CamKind = TEXT("front");
	FParse::Value(FCommandLine::Get(), TEXT("gripcam="), CamKind);
	// -gripcam=pick: a close-up of the pick-up at the table (use with -cutat=0)
	const FVector Aim = CamKind == TEXT("pick") ? OTable + FVector(0.f, 0.f, 3.f) : ODisp + FVector(0.f, -3.f, -2.f);
	const FVector CloseLoc = CamKind == TEXT("pick") ? Aim + FVector(-34.f, 44.f, 24.f) : CamKind == TEXT("side") ? Aim + FVector(-50.f, 4.f, 6.f) : CamKind == TEXT("top") ? Aim + FVector(-8.f, 12.f, 48.f) : Aim + FVector(-6.f, 50.f, 6.f);
	GCamClose = W->SpawnActor<ACameraActor>(CloseLoc, FRotationMatrix::MakeFromX(Aim - CloseLoc).Rotator());
	GCamClose->GetCameraComponent()->SetFieldOfView(34.f);
	GCamClose->GetCameraComponent()->SetConstraintAspectRatio(false);
}

void AGripTestGameMode::TickGrip(float Dt)
{
	if (!GSK || !GCR) return;
	const float t = T;
	// the bone positions as solved last frame
	const FTransform Hand = GSK->GetSocketTransform(TEXT("hand_r"), RTS_World);
	if (!bGrip0)
	{
		bGrip0 = true;
		GMcpLocal = Hand.InverseTransformPosition(GSK->GetSocketLocation(TEXT("middle_01_r")));
		GHandLocal = MeasureHandFrame();
		if (!GHand.Init(GSK, TEXT("r"), GRadii, &GSkin)) { GLOG("GRIP_PROBLEM GripHand init failed (finger bone names?)"); }
		else
		{
			for (int32 f = 0; f < 5; ++f)
			{
				GLOG("GRIP_GRIP %s closes about local %s %s %s, skin %.2f %.2f %.2f cm", FGripHand::Names[f], *GHand.Fing[f].Axis[0].ToString(),
					*GHand.Fing[f].Axis[1].ToString(), *GHand.Fing[f].Axis[2].ToString(), GHand.Fing[f].Radius[0], GHand.Fing[f].Radius[1], GHand.Fing[f].Radius[2]);
			}
		}
		GLOG("GRIP_GRIP mcp_local=%s", *GMcpLocal.ToString());
		if (GObj == TEXT("bat") && !GHandL.Init(GSK, TEXT("l"), GRadii, &GSkin)) GLOG("GRIP_PROBLEM left GripHand init failed");
		if (GObj == TEXT("ring") && GHand.bOk)
		{
			const float Gap = 2.f * GHalf.Y + 0.05f;                       // the band's thickness, the pads just touching
			bPinch = DesignPinch(Gap, GPinchI, GPinchT, GPinchSw, GPinchMid, GPinchLine);
			FVector Mo, Lo; DesignPinch(Gap + 3.f, GOpenI, GOpenT, GOpenSw, Mo, Lo);    // the open pinch, 3 cm wider
			// which side the index takes: the one the ARM finds easiest over the whole motion (the grab in the box, the lift, the
			// display), never "the thumb on top": reaching down into the box that needs a palm-up hand, a forearm wrung round
			float Best = 1e9f;
			for (float Sg : { 1.f, -1.f })
			{
				GRingSign = Sg; GPinchRoll = 0.f;
				float C = 0.f;
				for (float Ts : { 2.3f, 3.2f, 4.2f, 5.0f, 5.8f })
				{
					FVector O, Ll, Pp, Ff; GripFrame(Ts, O, Ll, Pp, Ff);
					const FTransform H = HandFromGrip(O, Ll, Pp, Ff);
					FArmAngles Aa; float Ea = 0.f;
					const float Ci = ArmCost(H.GetLocation(), H.GetRotation(), false, &Aa, &Ea);
					C += FMath::Min(Ci, 50.f);
					GLOG("GRIP_DBG ring side %+.0f t=%.1f: cost %.2f pron %.0f flex %.0f dev %.0f elbow %.0f over %.0f (%s) turn %.0f", Sg, Ts, Ci, Aa.Pron, Aa.Flex, Aa.Dev, Aa.Elbow, Aa.Over, Aa.Worst, GPinchRoll);
				}
				GLOG("GRIP_GRIP ring pinch side %+.0f: the arm's cost over the motion %.2f", Sg, C);
				if (C < Best) { Best = C; GBestSign = Sg; }
			}
			GRingSign = GBestSign; GPinchRoll = 0.f;
			GLOG("GRIP_GRIP ring pinch: index %.0f %.0f %.0f, thumb %.0f %.0f %.0f swing %.0f, side %+.0f", GPinchI[0], GPinchI[1], GPinchI[2], GPinchT[0], GPinchT[1], GPinchT[2], GPinchSw, GRingSign);
		}
		if (FParse::Param(FCommandLine::Get(), TEXT("fpcam")))
		{
			GCamFP = GetWorld()->SpawnActor<ACameraActor>(GSK->GetSocketLocation(TEXT("Head")), FRotator::ZeroRotator);
			// first person: the eye sits inside the character's own head, so hide the head (as first-person games do)
			GSK->HideBoneByName(TEXT("Head"), EPhysBodyOp::PBO_None);
			GCamFP->GetCameraComponent()->SetFieldOfView(70.f);
			GCamFP->GetCameraComponent()->SetConstraintAspectRatio(false);
			if (APlayerController* PC = GetWorld()->GetFirstPlayerController()) PC->SetViewTarget(GCamFP);
		}
	}
	if (GCamFP)
	{
		// first person: the eyes (in front of the head bone, so the head's own mesh is behind the lens), looking at the object
		FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
		const FVector Eye = bBody0 ? GSK->GetSocketTransform(TEXT("Head"), RTS_World).TransformPosition(GEyeLocal) : GSK->GetSocketLocation(TEXT("Head")) + Fw * 11.f + Up * 6.f;
		GLook = GLook.IsZero() ? GBall->GetComponentLocation() : FMath::VInterpTo(GLook, GBall->GetComponentLocation(), Dt, 4.f);
		GCamFP->SetActorLocationAndRotation(Eye, FRotationMatrix::MakeFromX(GLook - Eye).Rotator());
		if (false) GLOG("GRIP_DBG4 t=%.2f body fwd %s head %s eye %s look %s nose? %s", T, *Fw.ToString(), *GSK->GetSocketLocation(TEXT("Head")).ToString(), *Eye.ToString(), *GLook.ToString(),
			*(GSK->GetSocketLocation(TEXT("ball_r")) - GSK->GetSocketLocation(TEXT("foot_r"))).ToString());
	}
	// Never feed the rig's own output back in as its goal. Before the reach the hand goes where the ANIMATION has it: the hidden
	// source mesh (the rig's input), not the visible one (its output). Reading the visible hand made a loop: whatever the rig did
	// last frame became this frame's goal, and after one bad first frame the hand stayed in the belly with a broken wrist.
	const FTransform HandAnim = GSrc->GetSocketTransform(TEXT("hand_r"), RTS_World);
	// Everything the rig does is scaled by rig_weight (0 by default): eased in only once the targets below are set, so the rig
	// never solves toward controls still at their defaults (the world origin)
	GCR->SetControlFloat(TEXT("rig_weight"), Smooth((t - 0.05f) / 0.4f));
	// the body: the head looks at what the hand reaches for or holds (the bat: at the ball's line, in front); a batting swing
	// turns the torso (into the backlift, through the hit, round into the follow-through)
	if (!FParse::Param(FCommandLine::Get(), TEXT("nobody")))
	{
		FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
		// (the batsman watches the bowler over the front, left, shoulder)
		const FVector Lk = GObj == TEXT("bat") ? Pv - Rt * 300.f + Fw * 60.f + Up * 20.f : GBall->GetComponentLocation();
		BodyPose(GObj == TEXT("bat") ? BatTorsoYaw(t) : 0.f, &Lk, Dt);
	}
		if (GObj == TEXT("slide")) TickSlide(t, Dt, Hand, HandAnim);
	else if (GObj == TEXT("bat")) TickBat(t, Dt, Hand, HandAnim);
	else
	{
	FVector O, L, P, F; GripFrame(t, O, L, P, F);
		const FTransform HGrip = HandFromGrip(O, L, P, F);
	
		// ---- hand target
		FTransform HT = HandAnim;
		if (t < 1.0f) { GHand0 = HandAnim; }
		else if (t < 2.3f)
		{
			// reach: to a point 7 cm back from the grip and 4 cm above it, then in
			const FTransform Pre(HGrip.GetRotation(), HGrip.GetLocation() - P * 7.f + FVector(0, 0, 4.f));
			const float a = Smooth((t - 1.0f) / 0.95f), b = Smooth((t - 1.95f) / 0.35f);
			const FVector Loc = FMath::Lerp(FMath::Lerp(GHand0.GetLocation(), Pre.GetLocation(), a), HGrip.GetLocation(), b);
			const FQuat Rot = FQuat::Slerp(GHand0.GetRotation(), HGrip.GetRotation(), Smooth((t - 1.0f) / 1.2f));
			HT = FTransform(Rot, Loc);
		}
		else HT = HGrip;
		// While the ball rests on the table, the hand is lifted by however much the fingers would go into the table: the fingers'
		// last pose (FK, measured thickness) placed on the PLANNED hand, worked out fresh every frame (never added up) and eased.
		// The fingers then close on the ball from a little higher, since they close until they touch.
		if (GripMode != TEXT("A") && GHand.bOk)
		{
			float Need = 0.f;
			if (!bPinch && t >= 1.5f && (!bAttached || t < GAttachT + 0.35f))   // only at the table; a pinch keeps its fingers clear by its turn
			{
				const float Top = OTable.Z - R;
				for (int32 f = 0; f < 5; ++f)
				{
					FVector Pos[4]; GHand.FK(f, GLastA[f], Pos);
					for (int32 j = 0; j < 3; ++j)
						for (int32 k = 0; k <= 4; ++k)
							Need = FMath::Max(Need, Top + 0.2f + GHand.Fing[f].Radius[j] - HT.TransformPosition(FMath::Lerp(Pos[j], Pos[j + 1], k / 4.f)).Z);
				}
			}
			GLift = FMath::FInterpTo(GLift, Need, Dt, 8.f);
			HT.AddToTranslation(FVector(0.f, 0.f, GLift));
		}
		if (GripMode != TEXT("A") && GHand.bOk)
		{
			// the elbow first (it takes the turn where it can), then the forearm and wrist kept inside their ranges: Two Bone IK gives
			// the hand exactly the rotation asked for, possible or not. A pinch turns about its pinch point (the pads stay on the
			// object, the wrist moves); other grips about the object's centre.
			HT = LimitHand(HT, (GObj == TEXT("ring") && bPinch) ? GPinchMid : HT.InverseTransformPosition(O), Dt);
		}
		if (GObj == TEXT("ring") && (GN % 30) == 0 && t > 2.8f)
			GLOG("GRIP_DBG t=%.2f drawn hand vs last target: %.2f cm, %.1f deg; planned grip vs target %.2f cm", t, FVector::Dist(Hand.GetLocation(), GLastHT.GetLocation()),
				FMath::RadiansToDegrees(Hand.GetRotation().AngularDistance(GLastHT.GetRotation())), FVector::Dist(HGrip.GetLocation(), HT.GetLocation()));
		if (bPinch && GHand.bOk)
		{
			const FGripShape Sh = ObjShape(Hand);
			bool bBoth = true;
			for (int32 f = 0; f <= 1; ++f)
			{
				FVector Pq[4]; for (int32 j = 0; j < 3; ++j) Pq[j] = Hand.InverseTransformPosition(GSK->GetSocketLocation(GHand.Fing[f].Bone[j]));
				Pq[3] = Hand.InverseTransformPosition(GSK->GetSocketLocation(GHand.Fing[f].Tip));
				FTransform Xd[3]; for (int32 j = 0; j < 3; ++j) Xd[j] = GSK->GetSocketTransform(GHand.Fing[f].Bone[j], RTS_World).GetRelativeTransform(Hand);
				float Pc, Sc = 1e9f, Tc; GHand.Clearance(f, Pq, &Sh, Hand, -1e9f, Pc, &Sc, &Tc, Xd);
				bBoth &= Sc < 0.1f;
			}
			GLastPinchTouch = bBoth;
		}
		if (GObj == TEXT("ring") && bPinch && t > 2.25f && t < 3.25f && (GN % 3) == 0)
		{
			// debug: the designed pads, placed on the hand drawn last frame and on this frame's target, against the ring
			const FGripShape Sh = ObjShape(Hand);
			FVector Pi, Ni, Pt, Nt; GHand.Pad(1, GPinchI, Pi, Ni); GHand.Pad(0, GPinchT, Pt, Nt, GPinchSw);
			const FTransform Rel = HT.GetRelativeTransform(Hand);
			{
				FVector Oo, Ll, Pp, Ff; GripFrame(t, Oo, Ll, Pp, Ff);
				FVector Pi2, Ni2, Pt2, Nt2; GHand.Pad(1, GPinchI, Pi2, Ni2); GHand.Pad(0, GPinchT, Pt2, Nt2, GPinchSw);
				GLOG("GRIP_DBG3 t=%.2f O=%s target-mid=%s ipad=%s tpad=%s line=%s L=%s", t, *Oo.ToString(), *HT.TransformPosition(GPinchMid).ToString(),
					*HT.TransformPosition(Pi2).ToString(), *HT.TransformPosition(Pt2).ToString(), *HT.TransformVectorNoScale(GPinchLine).ToString(), *Ll.ToString());
			}
			GLOG("GRIP_DBG2 t=%.2f pads vs ring on the drawn hand: index %.2f thumb %.2f; on the target: index %.2f thumb %.2f; ring at %s attached=%d",
				t, Sh.Distance(Pi), Sh.Distance(Pt), Sh.Distance(Rel.TransformPosition(Pi)), Sh.Distance(Rel.TransformPosition(Pt)), *GBall->GetComponentLocation().ToString(), bAttached ? 1 : 0);
		}
		GLastHT = HT;
		GCR->SetControlTransform(TEXT("hand_ctl"), HT, EControlRigComponentSpace::WorldSpace);
		if (FParse::Param(FCommandLine::Get(), TEXT("gripdebug")) && (GN++ % 20) == 0)
			GLOG("GRIP_GDBG t=%.2f target=%s righand=%s skhand=%s srchand=%s crtick=%d sktick=%d", t, *HT.GetLocation().ToString(),
				*GCR->GetBoneTransform(TEXT("hand_r"), EControlRigComponentSpace::WorldSpace).GetLocation().ToString(), *Hand.GetLocation().ToString(),
				*GSrc->GetSocketLocation(TEXT("hand_r")).ToString(), GCR->IsComponentTickEnabled() ? 1 : 0, GSK->IsComponentTickEnabled() ? 1 : 0);
	
		if (GripMode == TEXT("A"))
		{
			// The pole (where the elbow points) lives in the character's frame, never as a fixed world offset: that one breaks as soon
			// as the character turns. Forward is measured from the feet (heel to toe), the right side from the shoulders. The pole sits
			// off the middle of the shoulder-to-hand line, down, out and a little back, one and a half upper arms away, so it can never
			// come near that line (a pole on the line leaves the elbow's plane undefined: it flips).
			const FVector Fwd = FVector((GSK->GetSocketLocation(TEXT("ball_r")) - GSK->GetSocketLocation(TEXT("foot_r")) + GSK->GetSocketLocation(TEXT("ball_l")) - GSK->GetSocketLocation(TEXT("foot_l"))) * FVector(1, 1, 0)).GetSafeNormal();
			FVector Right = GSK->GetSocketLocation(TEXT("upperarm_r")) - GSK->GetSocketLocation(TEXT("upperarm_l"));
			Right = (Right - FVector::DotProduct(Right, FVector::UpVector) * FVector::UpVector).GetSafeNormal();
			const FVector Sh = GSK->GetSocketLocation(TEXT("upperarm_r"));
			const float Upper = FVector::Dist(Sh, GSK->GetSocketLocation(TEXT("lowerarm_r")));
			const FVector Mid = 0.5f * (Sh + HT.GetLocation());
			FVector Dir = (-FVector::UpVector * 1.0f + Right * 0.6f - Fwd * 0.45f);
			const FVector Ax = (HT.GetLocation() - Sh).GetSafeNormal();
			Dir = (Dir - FVector::DotProduct(Dir, Ax) * Ax).GetSafeNormal();     // square to the shoulder-hand line
			const FVector Pole = Mid + Dir * (1.5f * Upper);
			GCR->SetControlTransform(TEXT("pole_ctl"), FTransform(Pole), EControlRigComponentSpace::WorldSpace);
			if (t >= 2.3f && !bClosed) { bClosed = true; GSrc->PlayAnimation(GStandGrip, false); GLOG("GRIP_GRIP close (library torch grip)"); }
		}
		else
		{
			// The fingers close the way real ones do (GripHand.cpp): relaxed during the reach, opened a little just before contact,
			// then closed base joint first until each finger's skin meets the ball (or the table under it, or the palm). The joint
			// pose goes to CR_GripB's FK finger controls (each bone's local transform), so what is drawn is exactly what was checked
			// against the ball: never inside it, and a finger that misses the ball stops at the palm instead of folding into it.
			const FGripShape Shape = ObjShape(Hand);
			const float Support = GObj == TEXT("ring") ? OTable.Z - R + 3.f : OTable.Z - R;          // the ring stands on a box
			const float TableZ = (!bAttached || t < GAttachT + 0.35f) ? Support : -1e9f;   // the surface under the hand, while it is there
			const float Margin = 0.03f;                   // fingers close until their skin is 0.3 mm from the surface: no visible gap
			const float s = Smooth((t - 1.9f) / 0.4f), c = Smooth((t - 2.3f) / 0.3f);
			const bool bFreeze = bAttached && t >= GAttachT + 0.6f;   // the hold is fixed once the ball is up: no re-solve, no flicker
			for (int32 f = 0; f < 5 && GHand.bOk; ++f)
			{
				const FGripFinger& G = GHand.Fing[f];
				float A[3];
				if (bFreeze && bHoldFixed) { A[0] = GHoldA[f][0]; A[1] = GHoldA[f][1]; A[2] = GHoldA[f][2]; }
				else
				{
					float Pre[3], Ac[3] = { 0.f, 0.f, 0.f };
					for (int32 j = 0; j < 3; ++j) Pre[j] = FMath::Lerp(G.Relaxed[j], G.Open[j], s);
					GHand.Clear(f, Pre, &Shape, Hand, TableZ, Margin);    // the reach never brushes the surface or the object (curl or open)
					if (GObj == TEXT("ring") && bPinch && f <= 1)
					{
						const float* Op = f == 0 ? GOpenT : GOpenI; const float* Pc = f == 0 ? GPinchT : GPinchI;
						for (int32 j = 0; j < 3; ++j) { Pre[j] = FMath::Lerp(G.Relaxed[j], Op[j], s); Ac[j] = Pc[j]; }
						if (f == 0) GThumbSw = c > 0.f ? FMath::Lerp(GOpenSw, GPinchSw, c) : GOpenSw * s;
					}
					else if (GObj == TEXT("ring") && f >= 2)
					{
						for (int32 j = 0; j < 3; ++j) Ac[j] = RTuck[f - 2][j];
						GHand.Clear(f, Ac, &Shape, Hand, TableZ, 0.2f);
					}
					else if (c > 0.f && GObj == TEXT("card") && f > 0)
					{
						// lateral pinch: the index hooked under the card; the other fingers tucked toward a fist, opened only as far as
						// the palm, the table or the card require
						static const float Tuck[3][3] = { {65, 85, 55}, {72, 90, 60}, {78, 95, 65} };
						for (int32 j = 0; j < 3; ++j) Ac[j] = f == 1 ? GHook[j] : Tuck[f - 2][j];
						GHand.Free(f, Ac, &Shape, Hand, TableZ, 0.1f);
					}
					else if (c > 0.f) GHand.Close(f, G.Open, Shape, Hand, TableZ, Margin, Ac);
					for (int32 j = 0; j < 3; ++j) A[j] = c > 0.f ? FMath::Lerp(Pre[j], Ac[j], c) : Pre[j];
					// a designed pose (the pinch) can still put a skin a few mm inside a small object: open that finger just until it is
					// clear, so the pad ends ON the surface, never in it
					if (GObj == TEXT("ring") && c > 0.f && f <= 1) GHand.Free(f, A, &Shape, Hand, -1e9f, 0.05f, f == 0 ? GThumbSw : 0.f);
					// and a pad that ended SHORT of it closes until its skin touches (a thumb that cannot quite make the designed pinch)
					if (GObj == TEXT("ring") && bPinch && c >= 0.999f && f <= 1) GHand.Touch(f, A, Shape, Hand, -1e9f, 0.03f, f == 0 ? GThumbSw : 0.f);
					if (bFreeze) { GHoldA[f][0] = A[0]; GHoldA[f][1] = A[1]; GHoldA[f][2] = A[2]; }
				}
				GLastA[f][0] = A[0]; GLastA[f][1] = A[1]; GLastA[f][2] = A[2];
				FVector Pos[4]; GHand.FK(f, A, Pos);
				const FString N = FGripHand::Names[f];
				// each finger bone's local transform to its FK control: the rig applies exactly this pose after the body solve
				FTransform Lc[3]; GHand.Locals(f, A, Lc, f == 0 && GObj == TEXT("ring") ? GThumbSw : 0.f);
				for (int32 j = 0; j < 3; ++j) GCR->SetControlTransform(*(G.Bone[j].ToString() + TEXT("_fk")), Lc[j], EControlRigComponentSpace::RigSpace);
				if (FParse::Param(FCommandLine::Get(), TEXT("gripdebug")) && (GN % 20) == 1 && t > 2.2f)
					GLOG("GRIP_FING t=%.2f %s angles %.0f %.0f %.0f", t, *N, A[0], A[1], A[2]);
			}
			if (bFreeze && !bHoldFixed) { bHoldFixed = true; GLOG("GRIP_GRIP hold fixed at t=%.2f", t); }
		}
	
		// ---- the ball: on the table until 2.6 s, then carried at a fixed offset from the hand (the socket the grip defines)
		// attach at CONTACT, not at a set time: once the grip's fingers touch the object (the pinch: thumb and index; otherwise two
		// fingers), or at the latest by 3.2 s. A grab on the clock locks in whatever offset the hand has at that moment.
		if ((t >= 2.6f && (bPinch ? GLastPinchTouch : GLastTouch >= 2)) || t >= 3.2f)
		{
			if (!bAttached)
			{
				bAttached = true; GAttachT = t;
				// attached where it is, relative to the hand that really holds it: snapping it to a planned offset makes it jump
				// (the hand may have been lifted off the plan), and the fingers keep closing on it until the hold is fixed
				const FTransform BallWanted(FrameQ(-P, L, F), O);
				GPopCm = FVector::Dist((BallWanted.GetRelativeTransform(HGrip) * Hand).GetLocation(), GBall->GetComponentLocation());
				GLOG("GRIP_GRIP attach where the ball is (a planned-offset snap would have moved it %.2f cm)", GPopCm);
				GPopCm = 0.f;
				GBall->AttachToComponent(GSK, FAttachmentTransformRules::KeepWorldTransform, TEXT("hand_r"));
			}
		}
	
	}
	// ---- measurements on the drawn skeleton, with the real thicknesses (measure_radii.py), in both modes:
	// fingers into the ball, the table and the palm; how many fingers touch the ball; the arm's clearance from the torso
	if (GHand.bOk && t > 0.1f && t < 1.0f)
	{
		// before the reach: the arm hangs as animated; its clearance from the torso (it was inside, from the feedback loop)
		GIdleArmMin = FMath::Min(GIdleArmMin, TorsoClearance(GSK->GetSocketLocation(TEXT("upperarm_r")), GSK->GetSocketLocation(TEXT("lowerarm_r")), GSK->GetSocketLocation(TEXT("hand_r")), nullptr));
	}
	if (GHand.bOk && t > 0.5f)
	{
		// the arm's joints on the DRAWN skeleton, against a person's ranges (ArmLimits): forearm rotation, wrist bend, elbow,
		// shoulder. Every frame, every case; a violation is a pose no person can make.
		FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
		const FArmAngles Aa = ArmLimits::Measure(GSK->GetSocketLocation(TEXT("upperarm_r")), GSK->GetSocketLocation(TEXT("lowerarm_r")),
			GSK->GetSocketLocation(TEXT("hand_r")), GSK->GetSocketQuaternion(TEXT("hand_r")), GHand.Thumb, GHand.Along, 1.f, Fw);
		if (Aa.Over > GJointOver) { GJointOver = Aa.Over; GJointWorst = FString::Printf(TEXT("right %s at t=%.2f"), Aa.Worst, t); }
		if (Aa.Over > 1.f) ++GJointOverFrames;
		GPronMin = FMath::Min(GPronMin, Aa.Pron); GPronMax = FMath::Max(GPronMax, Aa.Pron);
		GFlexMax = FMath::Max(GFlexMax, FMath::Abs(Aa.Flex)); GDevMax = FMath::Max(GDevMax, FMath::Abs(Aa.Dev));
		if (GHandL.bOk)
		{
			const FArmAngles Al = ArmLimits::Measure(GSK->GetSocketLocation(TEXT("upperarm_l")), GSK->GetSocketLocation(TEXT("lowerarm_l")),
				GSK->GetSocketLocation(TEXT("hand_l")), GSK->GetSocketQuaternion(TEXT("hand_l")), GHandL.Thumb, GHandL.Along, -1.f, Fw);
			if (Al.Over > GJointOver) { GJointOver = Al.Over; GJointWorst = FString::Printf(TEXT("left %s at t=%.2f"), Al.Worst, t); }
			if (Al.Over > 1.f && Aa.Over <= 1.f) ++GJointOverFrames;
			if ((GN % 15) == 7) GLOG("GRIP_JOINTS_L t=%.2f pron %.0f flex %.0f dev %.0f elbow %.0f shoulder_back %.0f over %.1f (%s)", t, Al.Pron, Al.Flex, Al.Dev, Al.Elbow, Al.ShoulderBack, Al.Over, Al.Worst);
		}
		if ((GN % 15) == 7) GLOG("GRIP_JOINTS t=%.2f pron %.0f flex %.0f dev %.0f elbow %.0f shoulder_back %.0f over %.1f (%s) elbow_swing %.0f", t, Aa.Pron, Aa.Flex, Aa.Dev, Aa.Elbow, Aa.ShoulderBack, Aa.Over, Aa.Worst, GPoleAng);
		if (t <= 1.9f) ++GN;
	}
	if (GHand.bOk && t > 1.9f)
	{
		const FTransform HandNow = GSK->GetSocketTransform(TEXT("hand_r"), RTS_World);
		const FGripShape Shape = ObjShape(HandNow);
		float BallPen = 0.f, PalmPen = 0.f, TablePen = 0.f; int32 Touch = 0; bool bThumb = false; const TCHAR* Worst = TEXT("-");
		for (int32 f = 0; f < 5; ++f)
		{
			const FGripFinger& G = GHand.Fing[f];
			FVector Pos[4];
			for (int32 j = 0; j < 3; ++j) Pos[j] = HandNow.InverseTransformPosition(GSK->GetSocketLocation(G.Bone[j]));
			Pos[3] = HandNow.InverseTransformPosition(GSK->GetSocketLocation(G.Tip));
			float Palm = 1e9f, Sh = 1e9f, Tb = 1e9f;
			// the drawn finger bones (the measured skin rides on them): contact is judged on the real skin
			FTransform Xd[3]; for (int32 j = 0; j < 3; ++j) Xd[j] = GSK->GetSocketTransform(G.Bone[j], RTS_World).GetRelativeTransform(HandNow);
			GHand.Clearance(f, Pos, &Shape, HandNow, (t > 2.0f && t < 3.2f && GObj != TEXT("slide") && GObj != TEXT("bat")) ? OTable.Z - R : -1e9f, Palm, &Sh, &Tb, Xd);
			if (GObj == TEXT("slide") && t > 1.5f)
			{
				FGripShape Tbx; Tbx.Kind = FGripShape::EKind::Box; Tbx.Half = FVector(21.f, 21.f, (OTable.Z - R) * 0.5f);
				Tbx.Xf = FTransform(FVector(OTable.X, OTable.Y, (OTable.Z - R) * 0.5f)).GetRelativeTransform(HandNow);
				float P3, Sb3, T3; GHand.Clearance(f, Pos, &Tbx, HandNow, -1e9f, P3, &Sb3, &T3, Xd);
				Tb = FMath::Min(Tb, Sb3);
			}
			if (GObj == TEXT("ring") && t > 2.0f && t < 3.2f)
			{
				// the ring box, as its real shape (4 x 4 x 3 cm), in the hand frame
				FGripShape Bx; Bx.Kind = FGripShape::EKind::Box; Bx.Half = FVector(2.f, 2.f, 1.5f);
				Bx.Xf = FTransform(FVector(GRingRest.X, GRingRest.Y, OTable.Z - R + 1.5f)).GetRelativeTransform(HandNow);
				float P2, Sb, T2; GHand.Clearance(f, Pos, &Bx, HandNow, -1e9f, P2, &Sb, &T2, Xd);
				Tb = FMath::Min(Tb, Sb);
			}
			if (-Sh > BallPen) { BallPen = -Sh; Worst = FGripHand::Names[f]; }
			if (GObj == TEXT("ring") && f <= 1 && (GN % 30) == 29 && bAttached)
			{
				// debug: each segment's skin clearance from the ring, and the designed pad's
				FString Seg;
				for (int32 sg = 0; sg < 3; ++sg)
				{
					float Mn = 1e9f;
					for (int32 q = 0; q <= 10; ++q) Mn = FMath::Min(Mn, Shape.Distance(FMath::Lerp(Pos[sg], Pos[sg + 1], q / 10.f)) - GHand.Fing[f].Radius[sg]);
					Seg += FString::Printf(TEXT(" seg%d %.2f"), sg, Mn);
				}
				FVector Pd, Nd; float Aa[3] = { f == 0 ? GPinchT[0] : GPinchI[0], f == 0 ? GPinchT[1] : GPinchI[1], f == 0 ? GPinchT[2] : GPinchI[2] };
				GHand.Pad(f, Aa, Pd, Nd, f == 0 ? GPinchSw : 0.f);
				GLOG("GRIP_DBG t=%.2f %s%s; designed pad %.2f from the ring, drawn tip %.2f", t, FGripHand::Names[f], *Seg, Shape.Distance(Pd), Shape.Distance(Pos[3]));
			}
			PalmPen = FMath::Max(PalmPen, -Palm);
			GTablePen = FMath::Max(GTablePen, -Tb); TablePen = FMath::Max(TablePen, -Tb);
			if (Sh < 0.1f) { ++Touch; if (f == 0) bThumb = true; }       // touching = skin within 1 mm: a visible gap is not a hold
		}
		GPalmPen = FMath::Max(GPalmPen, PalmPen);
		GLastTouch = Touch; GLastThumbTouch = bThumb;
		const TCHAR* ArmWhere = TEXT("-");
		const float ArmC = TorsoClearance(GSK->GetSocketLocation(TEXT("upperarm_r")), GSK->GetSocketLocation(TEXT("lowerarm_r")), GSK->GetSocketLocation(TEXT("hand_r")), &ArmWhere);
		GArmMin = FMath::Min(GArmMin, ArmC);
		if (ArmC < -3.f && GObj == TEXT("bat"))
		{
			FVector Pv, Nk, Up, Fw, Rt; BodyFrame(Pv, Nk, Up, Fw, Rt);
			const FVector Hd = GSK->GetSocketLocation(TEXT("hand_r")) - Pv;
			GLOG("GRIP_INSIDE t=%.3f arm %.1f cm (%s); right hand (fwd %.0f, right %.0f, up %.0f) from the pelvis; bat lean %.0f deg, wraps %.0f/%.0f", t, ArmC, ArmWhere,
				FVector::DotProduct(Hd, Fw), FVector::DotProduct(Hd, Rt), FVector::DotProduct(Hd, Up), FMath::RadiansToDegrees(GBatAdj.GetAngle()), GWrapR, GWrapL);
		}
		if (GCamFP)
		{
			// first person: the object's distance from the eye, and how near the forearm comes to the centre of the view
			const FVector Eye = GCamFP->GetActorLocation(), Fwd = GCamFP->GetActorForwardVector();
			const float Dist = FVector::Dist(Eye, GBall->GetComponentLocation());
			float Ang = 180.f;
			const FVector Fa = GSK->GetSocketLocation(TEXT("lowerarm_r")), Hd = GSK->GetSocketLocation(TEXT("hand_r"));
			for (int32 k = 0; k <= 7; ++k)      // the forearm from the elbow to 70 % of the way to the wrist (the hand itself holds the object up)
				Ang = FMath::Min(Ang, FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Fwd, (FMath::Lerp(Fa, Hd, k / 10.f) - Eye).GetSafeNormal()), -1.f, 1.f))));
			// is the object hidden by the hand, on the drawn skeleton?
			float Hide = 1e9f;
			{
				const FVector Ob = GBall->GetComponentLocation(), Dd = (Ob - Eye).GetSafeNormal(), En = Ob - Dd * 2.5f;
				for (int32 f = 0; f < 5; ++f)
					for (int32 j = 0; j < 3; ++j)
					{
						const FVector Pj = GSK->GetSocketLocation(GHand.Fing[f].Bone[j]);
						Hide = FMath::Min(Hide, FMath::PointDistToSegment(Pj, Eye, En) - GHand.Fing[f].Radius[j]);
					}
				Hide = FMath::Min(Hide, FMath::PointDistToSegment(GSK->GetSocketLocation(TEXT("hand_r")), Eye, En) - 3.f);
			}
			if (bAttached && t > GAttachT + 1.5f) { GFPDistMin = FMath::Min(GFPDistMin, Dist); GFPArmAngMin = FMath::Min(GFPArmAngMin, Ang); if (Hide < 0.f) ++GFPHidden; ++GFPFrames; }
			if ((GN % 15) == 0) GLOG("GRIP_FP t=%.2f object %.1f cm from the eye, forearm %.0f deg from the view centre, eye line clears the hand by %.1f cm", t, Dist, Ang, Hide);
		}
		if (bAttached && t > GAttachT + 0.6f)
		{
			GPenMax = FMath::Max(GPenMax, BallPen);
			if (BallPen > 0.2f) ++GPenFrames;
			GPenSum += BallPen; GTouchSum += Touch; GThumbSum += bThumb ? 1.f : 0.f; ++GDispFrames;
		}
		if ((++GN % 15) == 0)
			GLOG("GRIP_GRIP t=%.2f ball_pen=%.2fcm (%s) palm_pen=%.2fcm table_pen=%.2fcm touching=%d thumb=%d arm_torso=%.1fcm (%s) elbow_swing=%.0fdeg lift=%.1fcm", t, BallPen, Worst, PalmPen, TablePen, Touch, bThumb ? 1 : 0, ArmC, ArmWhere, GPoleAng, GLift);
	}

	float CutAt = 4.0f; FParse::Value(FCommandLine::Get(), TEXT("cutat="), CutAt);
	if (!bCut && t >= CutAt && GCamClose && !GCamFP)      // (first person keeps the eye camera)
	{
		bCut = true;
		if (APlayerController* PC = GetWorld()->GetFirstPlayerController()) PC->SetViewTarget(GCamClose);
	}
	if (t >= QuitAt - 0.05f && GDispFrames > 0 && !bDone)
	{
		GLOG("GRIP_RESULT grip mode=%s attach_pop_cm=%.2f ball_penetration_max_cm=%.2f frames_ball_penetrating=%d hold_mean_ball_penetration_cm=%.2f fingers_touching_mean=%.1f thumb_touching_pct=%.0f palm_penetration_max_cm=%.2f table_penetration_max_cm=%.2f arm_torso_clearance_min_cm=%.1f idle_arm_torso_min_cm=%.1f wrist_clamped_max_deg=%.0f fp_object_eye_min_cm=%.1f fp_forearm_from_centre_min_deg=%.0f fp_object_hidden_by_hand_pct=%.0f joint_over_max_deg=%.1f joint_over_frames=%d joint_worst=\"%s\" pron_range=%.0f..%.0f wrist_flex_max=%.0f wrist_dev_max=%.0f reach_short_max_cm=%.1f",
			*GripMode, GPopCm, GPenMax, GPenFrames, GPenSum / GDispFrames, GTouchSum / GDispFrames, 100.f * GThumbSum / GDispFrames, GPalmPen, GTablePen, GArmMin, GIdleArmMin, GWristClamp, GFPDistMin, GFPArmAngMin, GFPFrames ? 100.f * GFPHidden / GFPFrames : 0.f, GJointOver, GJointOverFrames, *GJointWorst, GPronMin, GPronMax, GFlexMax, GDevMax, GReachShort);
	}
}

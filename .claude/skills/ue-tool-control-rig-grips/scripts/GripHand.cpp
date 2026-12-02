// GripHand.cpp -- see GripHand.h. Bone names: <finger>_0<j>_<side> and <finger>_tip_<side> (UE style); rename for other rigs.
#include "GripHand.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "ReferenceSkeleton.h"

const TCHAR* FGripHand::Names[5] = { TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky") };

float FGripShape::Distance(const FVector& P) const
{
	const FVector L = Xf.InverseTransformPosition(P);
	if (Kind == EKind::Sphere) return L.Size() - Half.X;
	if (Kind == EKind::Cylinder)
	{
		const float Qr = FMath::Sqrt(L.X * L.X + L.Y * L.Y) - Half.X, Qz = FMath::Abs(L.Z) - Half.Z;
		return FMath::Sqrt(FMath::Square(FMath::Max(Qr, 0.f)) + FMath::Square(FMath::Max(Qz, 0.f))) + FMath::Min(FMath::Max(Qr, Qz), 0.f);
	}
	if (Kind == EKind::Torus) return FMath::Sqrt(FMath::Square(FMath::Sqrt(L.Y * L.Y + L.Z * L.Z) - Half.X) + L.X * L.X) - Half.Y;
	const FVector Q = L.GetAbs() - Half;
	const FVector Out(FMath::Max(Q.X, 0.f), FMath::Max(Q.Y, 0.f), FMath::Max(Q.Z, 0.f));
	return Out.Size() + FMath::Min(FMath::Max3(Q.X, Q.Y, Q.Z), 0.f);
}

bool FGripHand::Init(USkeletalMeshComponent* SK, const FString& Side, const TMap<FName, float>& Radii, const TMap<FName, TArray<FVector>>* SkinUVW)
{
	bOk = false;
	if (!SK || !SK->GetSkinnedAsset()) return false;
	const FReferenceSkeleton& RS = SK->GetSkinnedAsset()->GetRefSkeleton();
	const TArray<FTransform>& RL = RS.GetRefBonePose();
	TArray<FTransform> CS; CS.SetNum(RS.GetNum());
	for (int32 i = 0; i < RS.GetNum(); ++i) { const int32 P = RS.GetParentIndex(i); CS[i] = P >= 0 ? RL[i] * CS[P] : RL[i]; }
	auto Idx = [&](const FString& N) { return RS.FindBoneIndex(FName(*N)); };
	const int32 H = Idx(TEXT("hand_") + Side);
	if (H < 0) return false;
	const FTransform& HandCS = CS[H];
	auto Loc = [&](const FString& N) { const int32 i = Idx(N); return i >= 0 ? HandCS.InverseTransformPosition(CS[i].GetLocation()) : FVector::ZeroVector; };
	// the hand's own frame from the knuckles: along the fingers, toward the thumb, out of the palm (Palm = Along x Thumb)
	Along = Loc(TEXT("middle_01_") + Side).GetSafeNormal();
	Thumb = Loc(TEXT("index_01_") + Side) - Loc(TEXT("pinky_01_") + Side);
	Thumb = (Thumb - FVector::DotProduct(Thumb, Along) * Along).GetSafeNormal();
	Palm = FVector::CrossProduct(Along, Thumb);
	if (FVector::DotProduct(Loc(TEXT("thumb_03_") + Side), Palm) < 0.f) Palm = -Palm;     // a mirrored (left) hand
	KnuckleAlong = FVector::DotProduct(Loc(TEXT("middle_01_") + Side), Along);
	const float* PH = Radii.Find(FName(*(TEXT("palm_") + Side)));
	PalmHalf = PH ? *PH : 2.f;
	// relaxed: a gentle cascade, more closed toward the little finger; open: most of the curl taken out before contact
	static const float Rel[5][3] = { {5, 10, 10}, {10, 15, 10}, {14, 20, 12}, {18, 25, 15}, {22, 30, 18} };
	for (int32 f = 0; f < 5; ++f)
	{
		FGripFinger& G = Fing[f];
		G.bThumb = f == 0;
		int32 B[3];
		for (int32 j = 0; j < 3; ++j)
		{
			G.Bone[j] = FName(*FString::Printf(TEXT("%s_0%d_%s"), Names[f], j + 1, *Side));
			B[j] = RS.FindBoneIndex(G.Bone[j]);
			if (B[j] < 0) return false;
			if (const float* R = Radii.Find(G.Bone[j])) G.Radius[j] = *R;
			G.PadRadius[j] = G.Radius[j];
			if (const float* Rp = Radii.Find(FName(*(G.Bone[j].ToString() + TEXT("_pad"))))) G.PadRadius[j] = *Rp;
		}
		G.Tip = FName(*FString::Printf(TEXT("%s_tip_%s"), Names[f], *Side));
		const int32 T = RS.FindBoneIndex(G.Tip);
		G.RefLocal[0] = CS[B[0]].GetRelativeTransform(HandCS);
		const int32 Par = RS.GetParentIndex(B[0]);
		G.ParentInHand = Par >= 0 ? CS[Par].GetRelativeTransform(HandCS) : FTransform::Identity;
		G.RefLocal[1] = CS[B[1]].GetRelativeTransform(CS[B[0]]);
		G.RefLocal[2] = CS[B[2]].GetRelativeTransform(CS[B[1]]);
		const FVector TipCS = T >= 0 ? CS[T].GetLocation() : CS[B[2]].GetLocation() + (CS[B[2]].GetLocation() - CS[B[1]].GetLocation()) * 0.85f;
		G.TipLocal = CS[B[2]].InverseTransformPosition(TipCS);
		G.KnuckleAlong = FVector::DotProduct(HandCS.InverseTransformPosition(CS[B[G.bThumb ? 1 : 0]].GetLocation()), Along);
		// each joint's closing axis, measured: along the bone x toward the palm (the thumb: across the palm and into it),
		// snapped to the nearest local axis so it matches the IK rig's hinge limits (build_grip_rigs.py measures the same way)
		const FVector PalmCS = HandCS.TransformVectorNoScale(Palm), ThumbCS = HandCS.TransformVectorNoScale(Thumb);
		const FVector Toward = G.bThumb ? (-ThumbCS + 0.6f * PalmCS).GetSafeNormal() : PalmCS;
		for (int32 j = 0; j < 3; ++j)
		{
			const FVector Next = j < 2 ? CS[B[j + 1]].GetLocation() : TipCS;
			const FVector AlongJ = (Next - CS[B[j]].GetLocation()).GetSafeNormal();
			const FVector Bend = CS[B[j]].GetRotation().UnrotateVector(FVector::CrossProduct(AlongJ, Toward).GetSafeNormal());
			const int32 K = FMath::Abs(Bend.X) >= FMath::Max(FMath::Abs(Bend.Y), FMath::Abs(Bend.Z)) ? 0 : (FMath::Abs(Bend.Y) >= FMath::Abs(Bend.Z) ? 1 : 2);
			G.Axis[j] = FVector::ZeroVector; G.Axis[j][K] = Bend[K] > 0.f ? 1.f : -1.f;
			G.Relaxed[j] = Rel[f][j];
			G.Open[j] = Rel[f][j] * 0.3f;
		}
		if (G.bThumb)
		{
			// the thumb's base has a second motion that swings it round in front of the palm to oppose the fingers: the local
			// axis nearest (thumb direction x the part of the palm normal square to its closing direction), not the closing axis
			const FVector AlongT = (CS[B[1]].GetLocation() - CS[B[0]].GetLocation()).GetSafeNormal();
			FVector Pp = PalmCS - FVector::DotProduct(PalmCS, Toward) * Toward; Pp.Normalize();
			const FVector Sw = CS[B[0]].GetRotation().UnrotateVector(FVector::CrossProduct(AlongT, Pp).GetSafeNormal());
			int32 K2 = -1; float Best = -1.f;
			for (int32 k = 0; k < 3; ++k) if (G.Axis[0][k] == 0.f && FMath::Abs(Sw[k]) > Best) { Best = FMath::Abs(Sw[k]); K2 = k; }
			G.Axis2 = FVector::ZeroVector; if (K2 >= 0) G.Axis2[K2] = Sw[K2] > 0.f ? 1.f : -1.f;
		}
		if (G.bThumb)
		{
			// The thumb's axes from the geometry alone go wrong on some rigs (a MakeHuman thumb sits further round the palm than a
			// mannequin's: the "across the palm" axis came out as one that bends it BACKWARD, and every pinch missed by 7 mm with the
			// thumb hyperextended). So they are tested: each local axis, both signs, turns the joint 25 deg; the closing axis is the
			// one that brings the tip nearest the place a thumb closes to (in front of the index and middle fingers' middle joints,
			// a palm's half-thickness out); the base's swing is the remaining axis that does the most of the rest.
			const int32 I2 = RS.FindBoneIndex(FName(*(TEXT("index_02_") + Side))), M2 = RS.FindBoneIndex(FName(*(TEXT("middle_02_") + Side)));
			if (I2 >= 0 && M2 >= 0)
			{
				const FVector Goal = 0.5f * (CS[I2].GetLocation() + CS[M2].GetLocation()) + PalmCS * PalmHalf;
				auto TipAfter = [&](int32 j, const FVector& LocalAx, float Deg)
				{
					const FVector Hj = CS[B[j]].GetLocation();
					const FVector Aw = CS[B[j]].GetRotation().RotateVector(LocalAx);
					return Hj + FQuat(Aw, FMath::DegreesToRadians(Deg)).RotateVector(TipCS - Hj);
				};
				const float D0 = FVector::Dist(TipCS, Goal);
				FString Was = FString::Printf(TEXT("%s %s %s"), *G.Axis[0].ToString(), *G.Axis[1].ToString(), *G.Axis[2].ToString());
				for (int32 j = 0; j < 3; ++j)
				{
					float BestD = 1e9f; FVector BestA = G.Axis[j];
					for (int32 k = 0; k < 3; ++k) for (float sg : { 1.f, -1.f })
					{
						FVector Ax = FVector::ZeroVector; Ax[k] = sg;
						const float D = FVector::Dist(TipAfter(j, Ax, 25.f), Goal);
						if (D < BestD) { BestD = D; BestA = Ax; }
					}
					G.Axis[j] = BestA;
				}
				// the swing: of the two axes left at the base, the one (and sign) that brings the tip nearest the goal after the closing turn
				float BestS = 1e9f; FVector BestSw = G.Axis2;
				for (int32 k = 0; k < 3; ++k) for (float sg : { 1.f, -1.f })
				{
					if (G.Axis[0][k] != 0.f) continue;
					FVector Ax = FVector::ZeroVector; Ax[k] = sg;
					const float D = FVector::Dist(TipAfter(0, Ax, 25.f), Goal);
					if (D < BestS) { BestS = D; BestSw = Ax; }
				}
				G.Axis2 = BestSw;
				UE_LOG(LogTemp, Display, TEXT("GRIP_HAND %s thumb axes tested: close %s %s %s (geometry said %s), swing %s; tip %.1f cm from where it closes to"),
					*Side, *G.Axis[0].ToString(), *G.Axis[1].ToString(), *G.Axis[2].ToString(), *Was, *G.Axis2.ToString(), D0);
			}
		}
		if (G.bThumb) { G.Cap[0] = 40.f; G.Cap[1] = 55.f; G.Cap[2] = 70.f; }
		// the real skin: (u, v, w) in a frame from joint POSITIONS (u to the next joint, v the palm's normal square to u, w = u x v),
		// measured in Blender, which is mirrored from Unreal: w changes sign here. Into each bone's own frame, at the reference pose.
		if (SkinUVW)
			for (int32 j = 0; j < 3; ++j)
				if (const TArray<FVector>* Pts = SkinUVW->Find(G.Bone[j]))
				{
					const FVector Hj = CS[B[j]].GetLocation();
					const FVector Ej = j < 2 ? CS[B[j + 1]].GetLocation() : TipCS;
					const FVector U = (Ej - Hj).GetSafeNormal();
					const FVector V = (PalmCS - FVector::DotProduct(PalmCS, U) * U).GetSafeNormal();
					const FVector Wv = FVector::CrossProduct(U, V);
					for (const FVector& Q : *Pts) G.Skin[j].Add(CS[B[j]].InverseTransformPosition(Hj + U * Q.X + V * Q.Y - Wv * Q.Z));
					bSkin = true;
				}
	}
	bOk = true;
	return true;
}

void FGripHand::FK(int32 F, const float A[3], FVector Out[4], float Swing) const
{
	const FGripFinger& G = Fing[F];
	FTransform X = FTransform::Identity;      // the hand frame
	for (int32 j = 0; j < 3; ++j)
	{
		FTransform Lj = G.RefLocal[j];
		FQuat Q = Lj.GetRotation() * FQuat(G.Axis[j], FMath::DegreesToRadians(A[j]));
		if (j == 0 && G.bThumb && Swing != 0.f) Q = Q * FQuat(G.Axis2, FMath::DegreesToRadians(Swing));
		Lj.SetRotation(Q);
		X = Lj * X;
		Out[j] = X.GetLocation();
	}
	Out[3] = X.TransformPosition(G.TipLocal);
}

void FGripHand::FKX(int32 F, const float A[3], FTransform Out[3], float Swing) const
{
	const FGripFinger& G = Fing[F];
	FTransform X = FTransform::Identity;
	for (int32 j = 0; j < 3; ++j)
	{
		FTransform Lj = G.RefLocal[j];
		FQuat Q = Lj.GetRotation() * FQuat(G.Axis[j], FMath::DegreesToRadians(A[j]));
		if (j == 0 && G.bThumb && Swing != 0.f) Q = Q * FQuat(G.Axis2, FMath::DegreesToRadians(Swing));
		Lj.SetRotation(Q);
		X = Lj * X;
		Out[j] = X;
	}
}

float FGripHand::ClearA(int32 F, const float A[3], float Swing, const FGripShape* Shape, const FTransform& HandW, float TableZ, float& OutPalm, float* OutShape) const
{
	FVector P[4]; FK(F, A, P, Swing);
	FTransform X[3]; FKX(F, A, X, Swing);
	return Clearance(F, P, Shape, HandW, TableZ, OutPalm, OutShape, nullptr, X);
}

void FGripHand::Locals(int32 F, const float A[3], FTransform Out[3], float Swing) const
{
	const FGripFinger& G = Fing[F];
	for (int32 j = 0; j < 3; ++j)
	{
		Out[j] = G.RefLocal[j];
		FQuat Q = Out[j].GetRotation() * FQuat(G.Axis[j], FMath::DegreesToRadians(A[j]));
		if (j == 0 && G.bThumb && Swing != 0.f) Q = Q * FQuat(G.Axis2, FMath::DegreesToRadians(Swing));
		Out[j].SetRotation(Q.GetNormalized());
	}
	Out[0] = Out[0].GetRelativeTransform(G.ParentInHand);     // hand-relative -> relative to the real parent
}

void FGripHand::Pad(int32 F, const float A[3], FVector& OutPoint, FVector& OutNormal, float Swing) const
{
	// the pad faces the way the fingertip moves when the finger closes: (the last joint's closing axis, in the hand frame) x along
	const FGripFinger& G = Fing[F];
	FTransform X = FTransform::Identity;
	FVector P[4];
	for (int32 j = 0; j < 3; ++j)
	{
		FTransform Lj = G.RefLocal[j];
		FQuat Q = Lj.GetRotation() * FQuat(G.Axis[j], FMath::DegreesToRadians(A[j]));
		if (j == 0 && G.bThumb && Swing != 0.f) Q = Q * FQuat(G.Axis2, FMath::DegreesToRadians(Swing));
		Lj.SetRotation(Q);
		X = Lj * X;
		P[j] = X.GetLocation();
	}
	P[3] = X.TransformPosition(G.TipLocal);
	const FVector D = (P[3] - P[2]).GetSafeNormal();
	OutNormal = FVector::CrossProduct(X.TransformVectorNoScale(G.Axis[2]), D).GetSafeNormal();
	OutPoint = P[3] - D * FMath::Min(0.5f, 0.3f * FVector::Dist(P[3], P[2])) + OutNormal * G.PadRadius[2];
}

float FGripHand::ReachPad(int32 F, const FVector& Target, const FVector& WantNormal, float A[3], float& Swing) const
{
	// coordinate descent on the joint angles (and the thumb's swing): the pad onto the target, facing the way wanted, within
	// natural limits. A few hundred FK evaluations: cheap enough to run every frame.
	const FGripFinger& G = Fing[F];
	auto Cost = [&](const float* Ang, float Sw)
	{
		FVector Pt, Nn; Pad(F, Ang, Pt, Nn, Sw);
		float E = FVector::DistSquared(Pt, Target) + 4.f * FMath::Square(1.f - FVector::DotProduct(Nn, WantNormal));
		for (int32 j = 0; j < 3; ++j) { if (Ang[j] < -15.f) E += FMath::Square(Ang[j] + 15.f) * 0.01f; if (Ang[j] > G.Cap[j]) E += FMath::Square(Ang[j] - G.Cap[j]) * 0.01f; }
		if (FMath::Abs(Sw) > 60.f) E += FMath::Square(FMath::Abs(Sw) - 60.f) * 0.01f;
		return E;
	};
	const int32 NP = G.bThumb ? 4 : 3;
	float Best = Cost(A, Swing);
	for (float Step = 8.f; Step >= 0.25f; Step *= 0.5f)
		for (int32 Sweep = 0; Sweep < 8; ++Sweep)
		{
			bool bMoved = false;
			for (int32 p = 0; p < NP; ++p)
				for (int32 sgn = -1; sgn <= 1; sgn += 2)
				{
					float T[3] = { A[0], A[1], A[2] }; float Sw = Swing;
					if (p < 3) T[p] += sgn * Step; else Sw += sgn * Step;
					const float C = Cost(T, Sw);
					if (C < Best) { Best = C; A[0] = T[0]; A[1] = T[1]; A[2] = T[2]; Swing = Sw; bMoved = true; }
				}
			if (!bMoved) break;
		}
	FVector Pt, Nn; Pad(F, A, Pt, Nn, Swing);
	return FVector::Dist(Pt, Target);
}

float FGripHand::Clearance(int32 F, const FVector Pos[4], const FGripShape* Shape, const FTransform& HandW, float TableZ, float& OutPalm, float* OutShape, float* OutTable, const FTransform* X) const
{
	const FGripFinger& G = Fing[F];
	float Sh = 1e9f, Tb = 1e9f; OutPalm = 1e9f;
	// the held object against the REAL skin, where it is measured (a segment without skin points falls back to its pad capsule)
	bool bSegSkin[3] = { false, false, false };
	if (Shape && X)
		for (int32 j = 0; j < 3; ++j)
			if (G.Skin[j].Num())
			{
				bSegSkin[j] = true;
				for (const FVector& Q : G.Skin[j]) Sh = FMath::Min(Sh, Shape->Distance(X[j].TransformPosition(Q)));
			}
	for (int32 s = 0; s < 3; ++s)
		for (int32 k = 0; k <= 5; ++k)
		{
			const FVector P = FMath::Lerp(Pos[s], Pos[s + 1], k / 5.f);
			const float R = G.Radius[s];
			if (Shape && !bSegSkin[s]) Sh = FMath::Min(Sh, Shape->Distance(P) - G.PadRadius[s]);   // the held object meets the pad side
			if (TableZ > -1e8f) Tb = FMath::Min(Tb, HandW.TransformPosition(P).Z - TableZ - R);
			// the palm: a point of this finger that has curled back past its own knuckle (over the palm) must stay outside the
			// palm's skin. The knuckle segment never counts, and the thumb is measured from its middle joint (its base lies
			// over the palm by nature).
			if (s > 0 && FVector::DotProduct(P, Along) < G.KnuckleAlong - 0.5f)
				OutPalm = FMath::Min(OutPalm, FVector::DotProduct(P, Palm) - PalmHalf - R);
		}
	if (OutShape) *OutShape = Sh;
	if (OutTable) *OutTable = Tb;
	return FMath::Min3(Sh, Tb, OutPalm);
}

void FGripHand::Free(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin, float Swing) const
{
	float PalmC;
	for (int32 n = 0; n < 60; ++n)
	{
		if (ClearA(F, A, Swing, Shape, HandW, TableZ, PalmC) >= Margin)
		{
			if (n > 0)
				for (float St = 0.5f; St > 0.05f; St *= 0.5f)
				{
					float U[3] = { A[0] + St, A[1] + St, A[2] + St };
					if (ClearA(F, U, Swing, Shape, HandW, TableZ, PalmC) >= Margin) { A[0] = U[0]; A[1] = U[1]; A[2] = U[2]; }
				}
			return;
		}
		for (int32 j = 0; j < 3; ++j) A[j] = FMath::Max(A[j] - 1.f, -10.f);
	}
}

void FGripHand::Touch(int32 F, float A[3], const FGripShape& Shape, const FTransform& HandW, float TableZ, float Margin, float Swing) const
{
	// each joint on its own (a small coordinate search): the skin's nearest point to the object can slide sideways as the whole
	// finger curls, so "all joints together" can miss by a millimetre or two in both directions (a thumb did: 1.4 mm either way)
	const FGripFinger& G = Fing[F];
	float PalmC;
	auto At = [&](const float* U) { float Sh = 1e9f; ClearA(F, U, Swing, &Shape, HandW, TableZ, PalmC, &Sh); return Sh; };
	auto Cost = [&](const float* U)
	{
		const float S = At(U);
		float C = S < Margin ? 100.f * (Margin - S) : S - Margin;
		for (int32 k = 0; k < 3; ++k) { C += 0.002f * FMath::Abs(U[k] - A[k]); if (U[k] > G.Cap[k] + 10.f) C += 0.05f * (U[k] - G.Cap[k] - 10.f); }
		return C;
	};
	const float S0 = At(A);
	if (S0 <= Margin + 0.07f && S0 >= Margin) return;
	float B[3] = { A[0], A[1], A[2] }, Best = Cost(B);
	for (float St = 4.f; St >= 0.125f; St *= 0.5f)
		for (int32 Sweep = 0; Sweep < 10; ++Sweep)
		{
			bool bMoved = false;
			for (int32 k = 0; k < 3; ++k) for (float sg : { 1.f, -1.f })
			{
				float U[3] = { B[0], B[1], B[2] }; U[k] += sg * St;
				const float C = Cost(U);
				if (C < Best) { Best = C; B[0] = U[0]; B[1] = U[1]; B[2] = U[2]; bMoved = true; }
			}
			if (!bMoved) break;
		}
	static int32 NLog = 0;
	if (NLog++ < 4) UE_LOG(LogTemp, Display, TEXT("GRIP_TOUCH %s from %.2f cm -> %.2f cm (joints %+.1f %+.1f %+.1f deg)"), Names[F], S0, At(B), B[0] - A[0], B[1] - A[1], B[2] - A[2]);
	A[0] = B[0]; A[1] = B[1]; A[2] = B[2];
}

void FGripHand::Tuck(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin) const
{
	const FGripFinger& G = Fing[F];
	float PalmC;
	float T[3] = { A[0], A[1], A[2] };
	for (int32 n = 0; n < 20; ++n)
	{
		if (ClearA(F, T, 0.f, Shape, HandW, TableZ, PalmC) >= Margin) { A[0] = T[0]; A[1] = T[1]; A[2] = T[2]; return; }
		bool bMoved = false;
		for (int32 j = 0; j < 3; ++j) if (T[j] < G.Cap[j]) { T[j] = FMath::Min(T[j] + 5.f, G.Cap[j]); bMoved = true; }
		if (!bMoved) break;
	}
	Free(F, A, Shape, HandW, TableZ, Margin);
}

void FGripHand::Clear(int32 F, float A[3], const FGripShape* Shape, const FTransform& HandW, float TableZ, float Margin) const
{
	float Tc[3] = { A[0], A[1], A[2] }, Fc[3] = { A[0], A[1], A[2] };
	Tuck(F, Tc, Shape, HandW, TableZ, Margin);
	Free(F, Fc, Shape, HandW, TableZ, Margin);
	float Pc;
	const float Ct = ClearA(F, Tc, 0.f, Shape, HandW, TableZ, Pc);
	const float Cf = ClearA(F, Fc, 0.f, Shape, HandW, TableZ, Pc);
	auto Change = [&](const float* X) { return FMath::Abs(X[0] - A[0]) + FMath::Abs(X[1] - A[1]) + FMath::Abs(X[2] - A[2]); };
	const bool bTuck = (Ct >= Margin && Cf < Margin) || (Ct >= Margin && Cf >= Margin && Change(Tc) <= Change(Fc)) || (Ct < Margin && Cf < Margin && Ct > Cf);
	const float* W = bTuck ? Tc : Fc;
	A[0] = W[0]; A[1] = W[1]; A[2] = W[2];
}

void FGripHand::Close(int32 F, const float Start[3], const FGripShape& Shape, const FTransform& HandW, float TableZ, float Margin, float Out[3]) const
{
	const FGripFinger& G = Fing[F];
	float A[3] = { Start[0], Start[1], Start[2] };
	float PalmC;
	auto Hits = [&](const float* Ang) { return ClearA(F, Ang, 0.f, &Shape, HandW, TableZ, PalmC) < Margin; };
	// already touching at the start (the object came to the hand): open until free, every joint together
	for (int32 n = 0; n < 60 && Hits(A); ++n) for (int32 j = 0; j < 3; ++j) A[j] = FMath::Max(A[j] - 1.f, -10.f);
	// base joint first: it closes and the joints after it follow (a real finger curls, it does not bend at one joint);
	// when the finger touches, that joint stops and the next one closes on, so the finger wraps the surface
	static const float Follow[3] = { 1.f, 0.8f, 0.6f };
	for (int32 k = 0; k < 3; ++k)
		for (int32 n = 0; n < 200; ++n)
		{
			float T[3] = { A[0], A[1], A[2] };
			T[k] += 1.f;
			for (int32 j = k + 1; j < 3; ++j) T[j] = FMath::Min(T[j] + Follow[j - k], G.Cap[j]);
			if (T[k] > G.Cap[k]) break;
			if (Hits(T))
			{
				// the last degree, halved down to 1/16: the joint stops on the surface (a 1 degree step at a fingertip 8 cm out
				// is 1.4 mm, a visible gap)
				for (float St = 0.5f; St > 0.05f; St *= 0.5f)
				{
					float U[3] = { A[0], A[1], A[2] };
					U[k] += St;
					for (int32 j = k + 1; j < 3; ++j) U[j] = FMath::Min(U[j] + Follow[j - k] * St, G.Cap[j]);
					if (!Hits(U)) { A[0] = U[0]; A[1] = U[1]; A[2] = U[2]; }
				}
				break;
			}
			A[0] = T[0]; A[1] = T[1]; A[2] = T[2];
		}
	Out[0] = A[0]; Out[1] = A[1]; Out[2] = A[2];
}

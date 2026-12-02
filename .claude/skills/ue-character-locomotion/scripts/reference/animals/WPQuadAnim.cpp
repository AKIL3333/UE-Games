// The animals' pose (see WPQuadAnim.h). Everything is solved in component space from the reference pose each frame: no clip, no state left
// from the last frame (the gait engine on the game thread holds the time and the plants).
#include "WPQuadAnim.h"
#include "WPCommon.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"

namespace
{
	const FVector Lat(1, 0, 0), Fwd(0, 1, 0), Upv(0, 0, 1);
	inline FQuat QPitch(float Deg) { return FQuat(Lat, FMath::DegreesToRadians(Deg)); }    // + nose up
	inline FQuat QYaw(float Deg) { return FQuat(Upv, FMath::DegreesToRadians(-Deg)); }     // + toward the animal's left
	inline FQuat QRoll(float Deg) { return FQuat(Fwd, FMath::DegreesToRadians(Deg)); }     // + left side down
}

struct FWPQuadProxy : public FAnimInstanceProxy
{
	using FAnimInstanceProxy::FAnimInstanceProxy;
	FWPQuadIn In;
	int32 NB = -1;
	TArray<FTransform> RefCS; TArray<int32> Par;
	int32 Pelvis = -1, Spine = -1, Spine1 = -1, Spine2 = -1, Neck = -1, Neck1 = -1, Neck2 = -1, Head = -1, Jaw = -1, Ear[2] = { -1, -1 }, Tail[4] = { -1, -1, -1, -1 };
	int32 Clav[2] = { -1, -1 }, Leg[4][4];
	float PawH[4] = { 4, 4, 4, 4 };
	float ScapSign[2] = { 1.f, 1.f };          // the pitch that carries each shoulder joint forward about its blade's top (measured at Init)
	FVector SolvedPaw[4]; float Miss[4] = { 0, 0, 0, 0 }; int32 NaNs = 0;

	virtual void PreUpdate(UAnimInstance* I, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(I, Dt);
		const UWPQuadAnim* A = CastChecked<UWPQuadAnim>(I);
		In = A->In;
		if (const USkeletalMeshComponent* C = A->GetSkelMeshComponent()) In.Comp = C->GetComponentTransform();
	}

	int32 Find(const FBoneContainer& BC, const TCHAR* Name)
	{
		const int32 Mi = BC.GetReferenceSkeleton().FindBoneIndex(FName(Name));
		return Mi == INDEX_NONE ? -1 : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mi)).GetInt();
	}

	void Init(const FBoneContainer& BC)
	{
		NB = BC.GetCompactPoseNumBones(); RefCS.SetNum(NB); Par.SetNum(NB);
		for (int32 i = 0; i < NB; ++i)
		{
			const FCompactPoseBoneIndex CI(i); const FCompactPoseBoneIndex P = BC.GetParentBoneIndex(CI); Par[i] = P.GetInt();
			const FTransform L = BC.GetRefPoseTransform(CI);
			RefCS[i] = Par[i] >= 0 ? L * RefCS[Par[i]] : L;
		}
		Pelvis = Find(BC, TEXT("Pelvis")); Spine = Find(BC, TEXT("Spine")); Spine1 = Find(BC, TEXT("Spine1")); Spine2 = Find(BC, TEXT("Spine2"));
		Neck = Find(BC, TEXT("Neck")); Neck1 = Find(BC, TEXT("Neck1")); Neck2 = Find(BC, TEXT("Neck2")); Head = Find(BC, TEXT("Head")); Jaw = Find(BC, TEXT("Xtra_Mouth"));
		Ear[0] = Find(BC, TEXT("Ear_L")); Ear[1] = Find(BC, TEXT("Ear_R"));
		const TCHAR* TN[4] = { TEXT("Tail"), TEXT("Tail1"), TEXT("Tail2"), TEXT("Tail3") }; for (int32 k = 0; k < 4; ++k) Tail[k] = Find(BC, TN[k]);
		Clav[0] = Find(BC, TEXT("L_Clavicle")); Clav[1] = Find(BC, TEXT("R_Clavicle"));
		const TCHAR* S[2] = { TEXT("L"), TEXT("R") };
		for (int32 s = 0; s < 2; ++s)
		{
			Leg[s][0] = Find(BC, *FString::Printf(TEXT("%s_UpperArm"), S[s])); Leg[s][1] = Find(BC, *FString::Printf(TEXT("%s_Forearm"), S[s]));
			Leg[s][2] = Find(BC, *FString::Printf(TEXT("%s_Hand"), S[s])); Leg[s][3] = Find(BC, *FString::Printf(TEXT("%s_Finger0"), S[s]));
			Leg[2 + s][0] = Find(BC, *FString::Printf(TEXT("%s_Thigh"), S[s])); Leg[2 + s][1] = Find(BC, *FString::Printf(TEXT("%s_Calf"), S[s]));
			Leg[2 + s][2] = Find(BC, *FString::Printf(TEXT("%s_Foot"), S[s])); Leg[2 + s][3] = Find(BC, *FString::Printf(TEXT("%s_Toe0"), S[s]));
		}
		for (int32 l = 0; l < 4; ++l) if (Leg[l][3] >= 0) PawH[l] = FMath::Max(1.f, RefCS[Leg[l][3]].GetLocation().Z);
		for (int32 s = 0; s < 2; ++s) if (Clav[s] >= 0 && Leg[s][0] >= 0)
		{
			const FVector R = RefCS[Leg[s][0]].GetLocation() - RefCS[Clav[s]].GetLocation();
			ScapSign[s] = FVector::DotProduct(QPitch(10.f).RotateVector(R) - R, Fwd) >= 0.f ? 1.f : -1.f;
		}
		for (int32 l = 0; l < 4; ++l) if (Leg[l][3] >= 0)
			UE_LOG(LogWP, Display, TEXT("WP_LEG %d A=%.1f B=%.1f L23=%.1f pawH=%.1f hipZ=%.1f hipY=%.1f pawY=%.1f"), l, (RefCS[Leg[l][1]].GetLocation() - RefCS[Leg[l][0]].GetLocation()).Size(),
				(RefCS[Leg[l][2]].GetLocation() - RefCS[Leg[l][1]].GetLocation()).Size(), (RefCS[Leg[l][3]].GetLocation() - RefCS[Leg[l][2]].GetLocation()).Size(), PawH[l],
				RefCS[Leg[l][0]].GetLocation().Z, RefCS[Leg[l][0]].GetLocation().Y, RefCS[Leg[l][3]].GetLocation().Y);
		UE_LOG(LogWP, Display, TEXT("WP_QUADANIM bones=%d pelvis=%d head=%d legs=%d,%d,%d,%d tail=%d"), NB, Pelvis, Head, Leg[0][3], Leg[1][3], Leg[2][3], Leg[3][3], Tail[0]);
	}

	/** turn a bone and everything below it about a point (component space), skipping the subtrees of Skip */
	void RotTree(TArray<FTransform>& CS, int32 B, const FQuat& Q, const FVector& Pivot, std::initializer_list<int32> Skip = {})
	{
		if (B < 0) return;
		TArray<bool, TInlineAllocator<96>> In_; In_.SetNumZeroed(NB);
		for (int32 i = B; i < NB; ++i)
		{
			bool bIn = i == B || (Par[i] >= 0 && In_[Par[i]]);
			for (int32 s : Skip) if (i == s) bIn = false;
			In_[i] = bIn;
			if (!bIn) continue;
			CS[i].SetLocation(Pivot + Q.RotateVector(CS[i].GetLocation() - Pivot)); CS[i].SetRotation((Q * CS[i].GetRotation()).GetNormalized());
		}
	}
	void MoveTree(TArray<FTransform>& CS, int32 B, const FVector& D)
	{
		if (B < 0) return;
		TArray<bool, TInlineAllocator<96>> In_; In_.SetNumZeroed(NB);
		for (int32 i = B; i < NB; ++i) { In_[i] = i == B || (Par[i] >= 0 && In_[Par[i]]); if (In_[i]) CS[i].AddToTranslation(D); }
	}
	static FVector Dir(const FTransform& A, const FTransform& B) { return (B.GetLocation() - A.GetLocation()).GetSafeNormal(); }

	virtual bool Evaluate(FPoseContext& Output) override
	{
		const FBoneContainer& BC = Output.Pose.GetBoneContainer();
		if (NB != Output.Pose.GetNumBones()) Init(BC);
		Output.ResetToRefPose();
		if (Pelvis < 0 || Head < 0 || Leg[3][3] < 0) return true;
		TArray<FTransform> CS = RefCS;
		const FVector HipR = (RefCS[Leg[2][0]].GetLocation() + RefCS[Leg[3][0]].GetLocation()) * 0.5f;
		const FVector ShoR = (RefCS[Leg[0][0]].GetLocation() + RefCS[Leg[1][0]].GetLocation()) * 0.5f;
		const FVector Mid = (HipR + ShoR) * 0.5f;
		const float H = In.LegH;

		// ---- the body: the gait's pitch and roll about its middle, the lean into a turn, the leap's pitch; then the sit, the play bow and the
		// rear-up about the hips; then the offsets (the bob, a stalk's crouch, a sit's drop)
		const float AirP = In.AirPitch * In.AirW;
		RotTree(CS, Pelvis, QPitch(In.Pitch + AirP) * QRoll(In.Roll), Mid);
		const FVector Hip = (CS[Leg[2][0]].GetLocation() + CS[Leg[3][0]].GetLocation()) * 0.5f;
		RotTree(CS, Pelvis, QPitch(24.f * In.SitW - 21.f * In.BowW + 36.f * In.RearW + 4.f * In.TugW - 5.f * In.PushW + 5.f * In.SwimW), Hip);
		MoveTree(CS, Pelvis, In.BodyOff + Upv * (-0.42f * H * In.SitW - 0.17f * H * In.StalkW - 0.07f * H * In.TugW - 0.05f * H * In.PushW + 0.06f * H * In.RearW));
		// a breath: the chest lifts a little
		if (Spine2 >= 0) RotTree(CS, Spine2, QPitch(0.9f * In.Breath), CS[Spine2].GetLocation(), { Clav[0], Clav[1] });

		// ---- the spine: gathered and stretched by the gallop, bent into a turn (the front half follows the head)
		if (Spine1 >= 0) RotTree(CS, Spine1, QPitch(In.SpinePitch * 0.5f) * QYaw(In.SpineYaw * 0.5f), CS[Spine1].GetLocation());
		if (Spine2 >= 0) RotTree(CS, Spine2, QPitch(In.SpinePitch * 0.5f) * QYaw(In.SpineYaw * 0.5f), CS[Spine2].GetLocation());

		// ---- the neck and head: the pose's carriage (a deer's neck raised from its grazing rest, a stalk's head level with the back, a howl
		// to the sky, the bow's head up), then the look at a point, spread down the neck (the shoulders stay: the clavicles hang from Neck)
		const float NeckP = In.NeckUpBase * (1.f - In.GrazeW) + In.NeckPitch - 22.f * In.StalkW + 32.f * In.HowlW + 22.f * In.BowW - 18.f * In.PushW - 14.f * In.TugW + 34.f * In.SwimW - 24.f * In.SitW * (1.f - In.HowlW) - 0.5f * AirP;
		if (Neck >= 0) RotTree(CS, Neck, QPitch(NeckP * 0.45f), CS[Neck].GetLocation(), { Clav[0], Clav[1] });
		if (Neck1 >= 0) RotTree(CS, Neck1, QPitch(NeckP * 0.35f), CS[Neck1].GetLocation());
		if (Neck2 >= 0) RotTree(CS, Neck2, QPitch(NeckP * 0.20f), CS[Neck2].GetLocation());
		RotTree(CS, Head, QPitch(In.HeadPitch + 28.f * In.HowlW - 8.f * In.StalkW - 22.f * In.SwimW), CS[Head].GetLocation());
		if (In.LookWt > 0.01f)
		{
			const FVector T = In.Comp.InverseTransformPosition(In.LookW); const FVector HP = CS[Head].GetLocation();
			const FVector D = (T - HP).GetSafeNormal();
			// the head's own forward now: the neck's direction carried through the body's turn
			const FVector Hf = (HP - CS[Neck2 >= 0 ? Neck2 : Neck].GetLocation()).GetSafeNormal();
			const float YawD = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(D.X, D.Y) - FMath::Atan2(Hf.X, Hf.Y)), -75.f, 75.f) * In.LookWt;
			const float PitD = FMath::Clamp(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(D.Z, -1.f, 1.f)) - FMath::Asin(FMath::Clamp(Hf.Z, -1.f, 1.f))), -40.f, 40.f) * In.LookWt;
			const float Sh[4] = { 0.30f, 0.25f, 0.2f, 0.25f }; const int32 NBn[4] = { Neck, Neck1, Neck2, Head };
			for (int32 k = 0; k < 4; ++k)
				if (NBn[k] >= 0) { if (k == 0) RotTree(CS, NBn[k], QYaw(YawD * Sh[k]) * QPitch(PitD * Sh[k] * 0.6f), CS[NBn[k]].GetLocation(), { Clav[0], Clav[1] });
					else RotTree(CS, NBn[k], QYaw(YawD * Sh[k]) * QPitch(PitD * Sh[k]), CS[NBn[k]].GetLocation()); }
		}
		// jaw, ears
		if (Jaw >= 0) RotTree(CS, Jaw, QPitch(-26.f * In.Jaw), CS[Jaw].GetLocation());
		for (int32 s = 0; s < 2; ++s) if (Ear[s] >= 0)
			RotTree(CS, Ear[s], QRoll((s == 0 ? -1.f : 1.f) * 22.f * In.EarsBack) * QPitch(55.f * In.EarsBack - 14.f * In.EarsUp), CS[Ear[s]].GetLocation());

		// ---- the tail: its carriage (tucked .. high), the drift a turn and a stop give it, the wag; each segment droops a little more
		if (Tail[0] >= 0)
		{
			const float Wag = In.TailWag * 22.f * FMath::Sin(In.TailWagT * 2.f * PI * 2.6f);
			for (int32 k = 0; k < 4; ++k)
			{
				if (Tail[k] < 0) continue;
				const float P = k == 0 ? -62.f * In.TailUp - 6.f * In.AirW + 25.f * In.SwimW * 0.f : (6.f + 4.f * k) * (1.f - 0.6f * FMath::Clamp(In.TailUp, 0.f, 1.f)) - 6.f * In.TailUp;
				const float Y = (k == 0 ? In.TailSide : In.TailSide * 0.35f) + Wag * (k == 0 ? 0.6f : 0.45f);
				RotTree(CS, Tail[k], QYaw(Y) * QPitch(P), CS[Tail[k]].GetLocation());
			}
		}

		// ---- the legs: the scapula follows its leg's reach; the metapodial set by its fold; two bones above it; the paw on the ground
		for (int32 l = 0; l < 4; ++l)
		{
			const int32 B0 = Leg[l][0], B1 = Leg[l][1], B2 = Leg[l][2], B3 = Leg[l][3];
			if (B0 < 0 || B1 < 0 || B2 < 0 || B3 < 0) continue;
			const bool bFront = l < 2;
			const float A = (RefCS[B1].GetLocation() - RefCS[B0].GetLocation()).Size(), Bl = (RefCS[B2].GetLocation() - RefCS[B1].GetLocation()).Size();
			const float L23 = (RefCS[B3].GetLocation() - RefCS[B2].GetLocation()).Size();
			FVector C = In.Comp.InverseTransformPosition(In.FootW[l]);
			FVector Nc = In.Comp.InverseTransformVectorNoScale(In.FootN[l]).GetSafeNormal(); if (Nc.IsNearlyZero()) Nc = Upv;
			if (In.Reach < 0.999f)
			{
				// toward the rest pose's paw under the (moved) body
				const FVector RestPaw = RefCS[B3].GetLocation() + (CS[B0].GetLocation() - RefCS[B0].GetLocation()) - Upv * PawH[l];
				C = FMath::Lerp(RestPaw, C, In.Reach);
			}
			if (bFront && Clav[l] >= 0)
			{
				// the shoulder blade swings with the leg (up to 22 deg about its top), carrying the shoulder joint toward the paw: the sign that
				// brings the joint nearer its wrist target is taken (measured, not assumed); the reach windows (AWPAnimal::MeasureSkeleton) count on it
				// (the direction is fixed per rig: a per-frame "nearer" test could flip it, and the front shook)
				const FVector C0 = CS[Clav[l]].GetLocation(), Js = CS[B0].GetLocation();
				const float Ahead = FVector::DotProduct(C - Js, Fwd);
				const float Ang = ScapSign[l] * FMath::Clamp(Ahead / (0.45f * H), -1.f, 1.f) * 22.f;
				RotTree(CS, Clav[l], QPitch(Ang), C0);
			}
			const FVector J0 = CS[B0].GetLocation();
			const FVector P3 = C + Nc * PawH[l];
			const FVector DRest = Dir(RefCS[B2], RefCS[B3]);
			const FVector D23 = QPitch(In.Fold[l]).RotateVector(DRest);
			FVector P2 = P3 - D23 * L23;
			FVector Dv = P2 - J0; float Dist = Dv.Size();
			const float MaxR = (A + Bl) * 0.998f;
			Miss[l] = FMath::Max(0.f, Dist - MaxR);
			Dist = FMath::Clamp(Dist, FMath::Abs(A - Bl) + 0.5f, MaxR);
			const FVector Dn = Dv.GetSafeNormal();
			FVector Pole = (bFront ? -Fwd : Fwd); Pole = Pole - Dn * FVector::DotProduct(Pole, Dn); Pole = Pole.GetSafeNormal();
			const float CosA = FMath::Clamp((A * A + Dist * Dist - Bl * Bl) / (2.f * A * Dist), -1.f, 1.f);
			const FVector J1 = J0 + Dn * A * CosA + Pole * A * FMath::Sqrt(FMath::Max(0.f, 1.f - CosA * CosA));
			const FVector P2s = J0 + Dn * Dist;
			const FVector P3s = P2s + D23 * L23;
			// a NaN input (measured: a fold from a fractional power of sin(PI) < 0) must never reach the bones: the leg keeps its rest shape
			if (J1.ContainsNaN() || P2s.ContainsNaN() || P3s.ContainsNaN() || D23.ContainsNaN()) { ++NaNs; continue; }
			CS[B0] = FTransform((FQuat::FindBetweenNormals(Dir(RefCS[B0], RefCS[B1]), (J1 - J0).GetSafeNormal()) * RefCS[B0].GetRotation()).GetNormalized(), J0);
			CS[B1] = FTransform((FQuat::FindBetweenNormals(Dir(RefCS[B1], RefCS[B2]), (P2s - J1).GetSafeNormal()) * RefCS[B1].GetRotation()).GetNormalized(), J1);
			CS[B2] = FTransform((FQuat::FindBetweenNormals(DRest, D23) * RefCS[B2].GetRotation()).GetNormalized(), P2s);
			const FQuat Ground = FQuat::FindBetweenNormals(Upv, Nc) * QPitch(-In.ToeRoll[l]);
			CS[B3] = FTransform((Ground * RefCS[B3].GetRotation()).GetNormalized(), P3s);
			SolvedPaw[l] = In.Comp.TransformPosition(P3s - Nc * PawH[l]);
		}

		for (int32 i = 0; i < NB; ++i)
		{
			FTransform L = Par[i] >= 0 ? CS[i].GetRelativeTransform(CS[Par[i]]) : CS[i];
			L.SetScale3D(FVector::OneVector); L.NormalizeRotation();
			Output.Pose[FCompactPoseBoneIndex(i)] = L;
		}
		return true;
	}
};

FAnimInstanceProxy* UWPQuadAnim::CreateAnimInstanceProxy() { return new FWPQuadProxy(this); }

void UWPQuadAnim::NativePostEvaluateAnimation()
{
	Super::NativePostEvaluateAnimation();
	const FWPQuadProxy& P = GetProxyOnGameThread<FWPQuadProxy>();
	for (int32 l = 0; l < 4; ++l) { SolvedPaw[l] = P.SolvedPaw[l]; ReachMiss[l] = P.Miss[l]; }
	PoseNaNs = P.NaNs;
}

#include "WYAnim.h"
#include "WYCommon.h"
#include "WYHero.h"
#include "WYKitData.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "TwoBoneIK.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Misc/App.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "WYCharMove.h"
#include "WYSet.h"
#include "Components/StaticMeshComponent.h"

namespace
{
	void Sample(UAnimSequence* S, float T, FPoseContext& Out)
	{
		FAnimationPoseData P(Out);
		S->GetAnimationPose(P, FAnimExtractContext(static_cast<double>(T), false));
		if (Out.Pose.GetNumBones() > 0) Out.Pose[FCompactPoseBoneIndex(0)] = Out.Pose.GetBoneContainer().GetRefPoseTransform(FCompactPoseBoneIndex(0));
	}
	void Lerp(FPoseContext& A, const FPoseContext& B, float W)
	{
		if (W <= 0.001f) return;
		if (W >= 0.999f) { A.Pose.CopyBonesFrom(B.Pose); return; }
		for (FCompactPoseBoneIndex I : A.Pose.ForEachBoneIndex()) A.Pose[I].BlendWith(B.Pose[I], W);
		A.Pose.NormalizeRotations();
	}
	void LerpMasked(FPoseContext& A, const FPoseContext& B, float W, const TArray<bool>& Mask)
	{
		if (W <= 0.001f) return;
		for (FCompactPoseBoneIndex I : A.Pose.ForEachBoneIndex()) if (Mask.IsValidIndex(I.GetInt()) && Mask[I.GetInt()]) A.Pose[I].BlendWith(B.Pose[I], W);
		A.Pose.NormalizeRotations();
	}
	// the foot lock's numbers (an earlier game, SolveLock): a planted foot steps when the clip's foot is 22 cm from it (or the leg would
	// have to stretch past what the clip's own leg does), on a 0.16 s arc 6 cm high
	// (a catch-up step must lift: at 0.22 s and 4.5 cm it read as the foot sliding along the ground)
	constexpr float LockMaxOff = 22.f, LockStepT = 0.18f, LockStepH = 7.f;
}

struct FWYAnimProxy : public FAnimInstanceProxy
{
	using FAnimInstanceProxy::FAnimInstanceProxy;
	UAnimSequence *Idle = nullptr, *G[UWYAnim::NG] = {}, *JumpUp = nullptr, *Fall = nullptr, *Land = nullptr, *Push = nullptr, *PushLow = nullptr;
	UAnimSequence *Carry = nullptr, *PlankCarry = nullptr, *Balance = nullptr, *Stagger = nullptr, *Shot = nullptr;
	float IdleT = 0, IdleW = 1, GW[UWYAnim::NG] = {}, GT[UWYAnim::NG] = {}, AirW = 0, AirT = 0, FallW = 0, LandW = 0, LandT = 0, PushW = 0, PushT = 0, RollW = 0;
	float CarryW = 0, PlankW = 0, BalanceW = 0, ShotW = 0, ShotT = 0, StaggerW = 0, StaggerT = 0, LeanF = 0, LeanS = 0;
	FVector HandT[2], FootT[2]; float HandW[2] = { 0, 0 }, FootW[2] = { 0, 0 }; FVector ElbowDir[2], KneeDir[2];
	FTransform Comp = FTransform::Identity;
	TArray<bool> Upper; int32 MaskN = -1;
	FCompactPoseBoneIndex Spine = FCompactPoseBoneIndex(INDEX_NONE), Pelvis = FCompactPoseBoneIndex(INDEX_NONE), Neck = FCompactPoseBoneIndex(INDEX_NONE), Head = FCompactPoseBoneIndex(INDEX_NONE);
	FCompactPoseBoneIndex Arm[2][3], Leg[2][3];
	FVector FwdCS = FVector(1, 0, 0), LeftCS = FVector(0, -1, 0);
	FWYBodySolver* Body = nullptr;
	// the feet
	float FitW = 0.f, LockW = 1.f; FTransform PrevCT, NowCT; bool bResetIn = true; float GZ[2] = { 0, 0 }; FVector GN[2] = { FVector::UpVector, FVector::UpVector }; bool bG[2] = { false, false };
	float StepDz = 0.f;
	uint64 LockFrame = 0; bool bLocked[2] = { false, false }; float StepU[2] = { -1.f, -1.f }, ZMin[2] = { 1e9f, 1e9f };
	FVector Lock[2] = { FVector::ZeroVector, FVector::ZeroVector }, StepFrom[2] = { FVector::ZeroVector, FVector::ZeroVector }, Off[2] = { FVector::ZeroVector, FVector::ZeroVector }, LockT[2] = { FVector::ZeroVector, FVector::ZeroVector };
	/** heel to toe: once the heel lifts, the ball of the foot is held instead (LockToe) and the ankle rolls round it with the clip's own foot turn */
	bool bToe[2] = { false, false }; FVector LockToe[2] = { FVector::ZeroVector, FVector::ZeroVector }; float TZMin[2] = { 1e9f, 1e9f };
	FCompactPoseBoneIndex ToeB[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	bool Planted[2] = { false, false }; FVector DrawnCS[2] = { FVector::ZeroVector, FVector::ZeroVector }; float Drop = 0.f, DropV = 0.f; int32 Steps = 0, StepsReach = 0;
	float DbgDist[2] = { 0, 0 }, DbgNeed[2] = { 0, 0 }, DbgClipNeed[2] = { 0, 0 };
	// the head
	float LookYaw = 0.f, LookPitch = 0.f, LookW = 0.f;
	virtual ~FWYAnimProxy() override { WYWholeBodyFree(Body); }

	virtual void PreUpdate(UAnimInstance* I, float Dt) override
	{
		FAnimInstanceProxy::PreUpdate(I, Dt);
		UWYAnim* A = CastChecked<UWYAnim>(I);
		Idle = A->Idle; for (int32 k = 0; k < UWYAnim::NG; ++k) { G[k] = A->Gaits[k].Seq; GW[k] = A->GaitW[k]; GT[k] = A->GaitT[k]; }
		JumpUp = A->JumpUp; Fall = A->Fall; Land = A->Land; Push = A->Push; PushLow = A->PushLow; Carry = A->Carry; PlankCarry = A->PlankCarry;
		Balance = A->Balance; Stagger = A->Stagger; Shot = A->Shot;
		IdleT = A->IdleT; IdleW = A->IdleW; AirW = A->AirW; AirT = A->AirT; FallW = A->FallW; LandW = A->LandW; LandT = A->LandT;
		PushW = A->PushW; PushT = A->PushT; RollW = A->RollW; CarryW = A->CarryW; PlankW = A->PlankW; BalanceW = A->BalanceW; ShotW = A->ShotW; ShotT = A->ShotT;
		StaggerW = A->StaggerW; StaggerT = A->StaggerT; LeanF = A->LeanFwd; LeanS = A->LeanSide;
		for (int32 s = 0; s < 2; ++s) { HandT[s] = A->HandT[s]; FootT[s] = A->FootT[s]; HandW[s] = A->HandW[s]; FootW[s] = A->FootW[s]; ElbowDir[s] = A->ElbowDir[s]; KneeDir[s] = A->KneeDir[s]; }
		if (const USkeletalMeshComponent* C = A->GetSkelMeshComponent()) Comp = C->GetComponentTransform();
		FitW = A->FootFitW; LockW = A->FootLockW; PrevCT = A->PrevCT; NowCT = A->NowCT; StepDz = A->StepDzW;
		if (A->bFeetReset) { bResetIn = true; A->bFeetReset = false; }
		for (int32 s = 0; s < 2; ++s) { GZ[s] = A->GroundZ[s]; GN[s] = A->GroundN[s]; bG[s] = A->bGround[s]; }
		LookYaw = A->LookYaw; LookPitch = A->LookPitch; LookW = A->LookW;
		// what the last evaluation did, for the checks
		for (int32 s = 0; s < 2; ++s) { A->FootPlanted[s] = Planted[s]; A->FootDrawnCS[s] = DrawnCS[s]; }
		A->PelvisDrop = Drop; A->FootSteps = Steps; A->FootStepsReach = StepsReach;
		for (int32 s = 0; s < 2; ++s) { A->DbgDist[s] = DbgDist[s]; A->DbgNeed[s] = DbgNeed[s]; A->DbgClipNeed[s] = DbgClipNeed[s]; A->DbgToe[s] = bToe[s]; }
	}

	FCompactPoseBoneIndex Find(const FBoneContainer& BC, const TCHAR* Name)
	{
		const int32 Mi = BC.GetReferenceSkeleton().FindBoneIndex(FName(Name));
		return Mi == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mi));
	}

	void Init(const FBoneContainer& BC)
	{
		const int32 N = BC.GetCompactPoseNumBones(); Upper.Init(false, N); MaskN = N;
		const FReferenceSkeleton& RS = BC.GetReferenceSkeleton();
		for (int32 c = 0; c < N; ++c)
		{
			int32 Mi = BC.MakeMeshPoseIndex(FCompactPoseBoneIndex(c)).GetInt();
			while (Mi != INDEX_NONE) { if (RS.GetBoneName(Mi).ToString() == TEXT("Spine1")) { Upper[c] = true; break; } Mi = RS.GetParentIndex(Mi); }
		}
		Spine = Find(BC, TEXT("Spine")); Pelvis = Find(BC, TEXT("Pelvis")); Neck = Find(BC, TEXT("Neck")); Head = Find(BC, TEXT("Head"));
		const TCHAR* S[2] = { TEXT("L"), TEXT("R") };
		for (int32 s = 0; s < 2; ++s)
		{
			Arm[s][0] = Find(BC, *FString::Printf(TEXT("%s_UpperArm"), S[s])); Arm[s][1] = Find(BC, *FString::Printf(TEXT("%s_Forearm"), S[s])); Arm[s][2] = Find(BC, *FString::Printf(TEXT("%s_Hand"), S[s]));
			Leg[s][0] = Find(BC, *FString::Printf(TEXT("%s_Thigh"), S[s])); Leg[s][1] = Find(BC, *FString::Printf(TEXT("%s_Calf"), S[s])); Leg[s][2] = Find(BC, *FString::Printf(TEXT("%s_Foot"), S[s]));
		}
		// the body's forward and left in component space, from the reference pose (the toes ahead of the ankles; the left hip)
		const FCompactPoseBoneIndex Toe[2] = { Find(BC, TEXT("L_Toe0")), Find(BC, TEXT("R_Toe0")) }; ToeB[0] = Toe[0]; ToeB[1] = Toe[1];
		auto RefCS = [&](FCompactPoseBoneIndex i) { return FAnimationRuntime::GetComponentSpaceTransformRefPose(RS, BC.MakeMeshPoseIndex(i).GetInt()).GetLocation(); };
		if (Toe[0].GetInt() != INDEX_NONE && Toe[1].GetInt() != INDEX_NONE && Leg[0][2].GetInt() != INDEX_NONE && Leg[1][2].GetInt() != INDEX_NONE)
		{
			FVector F = RefCS(Toe[0]) - RefCS(Leg[0][2]) + RefCS(Toe[1]) - RefCS(Leg[1][2]); F.Z = 0.f; if (!F.IsNearlyZero()) FwdCS = F.GetSafeNormal();
			FVector Lf = RefCS(Leg[0][0]) - RefCS(Leg[1][0]); Lf.Z = 0.f; if (!Lf.IsNearlyZero()) LeftCS = Lf.GetSafeNormal();
		}
	}

	void Lean(FPoseContext& Out)
	{
		if (Spine.GetInt() == INDEX_NONE || (FMath::Abs(LeanF) < 0.05f && FMath::Abs(LeanS) < 0.05f)) return;
		FTransform& T = Out.Pose[Spine];
		T.SetRotation(T.GetRotation() * (FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(LeanS)) * FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(-LeanF))));
	}

	void Limb(FCSPose<FCompactPose>& CS, const FCompactPoseBoneIndex* B, const FVector& TargetW, float W, const FVector& PoleDirC, TArray<FBoneTransform>& Out)
	{
		if (W <= 0.001f || B[0].GetInt() == INDEX_NONE || B[1].GetInt() == INDEX_NONE || B[2].GetInt() == INDEX_NONE) return;
		FTransform A = CS.GetComponentSpaceTransform(B[0]), J = CS.GetComponentSpaceTransform(B[1]), E = CS.GetComponentSpaceTransform(B[2]);
		const FVector TC = FMath::Lerp(E.GetLocation(), Comp.InverseTransformPosition(TargetW), W);
		const FQuat EndRot = E.GetRotation();
		AnimationCore::SolveTwoBoneIK(A, J, E, J.GetLocation() + PoleDirC * 40.f, TC, false, 1.f, 1.f);
		E.SetRotation(EndRot);
		Out.Add(FBoneTransform(B[0], A)); Out.Add(FBoneTransform(B[1], J)); Out.Add(FBoneTransform(B[2], E));
	}

	/** the correctors: each planted foot held where it landed in the world (stepping on an arc when the body leaves it behind), each foot
	 *  fitted onto the ground traced under it, the pelvis lowered for a foot below him, the foot turned to the surface. Every bone read is
	 *  written back explicitly in parent-to-child order (an FCSPose caches what it reads: an earlier game's trap). */
	void Feet(FPoseContext& Output)
	{
		if (Pelvis.GetInt() == INDEX_NONE) return;
		for (int32 s = 0; s < 2; ++s) for (int32 b = 0; b < 3; ++b) if (Leg[s][b].GetInt() == INDEX_NONE) return;
		FCSPose<FCompactPose> CS; CS.InitPose(Output.Pose);
		FTransform PelT = CS.GetComponentSpaceTransform(Pelvis);
		FTransform Tr[2][3]; for (int32 s = 0; s < 2; ++s) for (int32 b = 0; b < 3; ++b) Tr[s][b] = CS.GetComponentSpaceTransform(Leg[s][b]);
		// the step up: the clip lifts the pelvis 43 cm while the root motion lifts the capsule as much; take the capsule's rise out once
		if (FMath::Abs(StepDz) > 0.1f)
		{
			PelT.AddToTranslation(FVector(0, 0, -StepDz)); for (int32 s = 0; s < 2; ++s) for (int32 b = 0; b < 3; ++b) Tr[s][b].AddToTranslation(FVector(0, 0, -StepDz));
			if (FitW <= 0.001f)
			{
				Planted[0] = Planted[1] = false;
				CS.SetComponentSpaceTransform(Pelvis, PelT);
				for (int32 s = 0; s < 2; ++s) for (int32 b = 0; b < 3; ++b) CS.SetComponentSpaceTransform(Leg[s][b], Tr[s][b]);
				FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose); return;
			}
		}
		FVector Fit[2], Rel[2];
		for (int32 s = 0; s < 2; ++s)
		{
			Fit[s] = Tr[s][2].GetLocation() + FVector(0, 0, bG[s] ? GZ[s] : 0.f);
			// the clip's ankle-to-toe this frame (the toe's local offset turned by the clip's foot: no toe transform is read from the CS pose)
			Rel[s] = ToeB[s].GetInt() != INDEX_NONE ? Tr[s][2].TransformVector(Output.Pose[ToeB[s]].GetTranslation()) : FVector::ZeroVector;
		}
		if (GFrameCounter != LockFrame)
		{
			LockFrame = GFrameCounter; const float Dt = FMath::Clamp((float)FApp::GetDeltaTime(), 0.f, 0.1f);
			const bool bJump = bResetIn || (NowCT.GetLocation() - PrevCT.GetLocation()).Size() > 150.f;
			for (int32 s = 0; s < 2; ++s)
			{
				const FVector Ac = Tr[s][2].GetLocation(), Tc = Ac + Rel[s];
				if (bJump) { bLocked[s] = false; bToe[s] = false; StepU[s] = -1.f; Off[s] = FVector::ZeroVector; ZMin[s] = Ac.Z; TZMin[s] = Tc.Z; }
				else
				{
					auto Ride = [&](FVector& P) { P = NowCT.InverseTransformPosition(PrevCT.TransformPosition(P)); };
					Ride(Lock[s]); Ride(LockToe[s]); Ride(StepFrom[s]);
				}
				// the heel is down while the clip's ankle is within 1.2 cm of its lowest lately, the ball while the toe is within 2.5 cm of its own
				// (each lowest creeps up 6 cm/s, so a new clip's stance is found)
				ZMin[s] = FMath::Min(ZMin[s] + Dt * 6.f, Ac.Z); TZMin[s] = FMath::Min(TZMin[s] + Dt * 6.f, Tc.Z);
				const bool bHeel = Ac.Z < ZMin[s] + 1.2f, bBall = Tc.Z < TZMin[s] + 2.5f;
				const int32 o = 1 - s;
				if (StepU[s] >= 0.f)
				{
					StepU[s] += Dt / LockStepT;
					if (StepU[s] >= 1.f) { StepU[s] = -1.f; bLocked[s] = bHeel || bBall; bToe[s] = !bHeel && bBall; Lock[s] = Fit[s]; LockToe[s] = Fit[s] + Rel[s]; Off[s] = FVector::ZeroVector; }
				}
				else if (bLocked[s])
				{
					// heel off: the foot rolls over the ball, the toe held where it stands (holding the heel down till the ankle had risen 3.5 cm left the
					// hip to outrun it: 138 of 213 catch-up steps a run were legs stretched past their reach at toe-off)
					if (!bToe[s] && !bHeel) { bToe[s] = true; LockToe[s] = Lock[s] + Rel[s]; }
					const FVector Held = bToe[s] ? LockToe[s] - Rel[s] : Lock[s];
					if (bToe[s] && !bBall) { bLocked[s] = false; bToe[s] = false; Off[s] = Held - Fit[s]; }
					else
					{
						// a foot steps when the clip's foot has moved on 22 cm from it, or when the leg truly cannot hold it (the solve clamps at 0.995 of
						// the leg)...
						const float Dist = FVector::Dist2D(Held, Fit[s]);
						const FVector Hq = Tr[s][0].GetLocation() - FVector(0, 0, Drop);
						const float Lleg = (Tr[s][1].GetLocation() - Tr[s][0].GetLocation()).Size() + (Tr[s][2].GetLocation() - Tr[s][1].GetLocation()).Size();
						const float Need = (Held - Hq).Size() / FMath::Max(Lleg, 1.f), ClipNeed = (Fit[s] - Hq).Size() / FMath::Max(Lleg, 1.f);
						DbgDist[s] = Dist; DbgNeed[s] = Need; DbgClipNeed[s] = ClipNeed;
						// ...past what the clip's own leg needs, not past a fixed share: a walking leg is all but straight at heel strike and a standing
						// one is straight (99-99.7 % of its length), so "past 99 %" stepped the feet in place while he stood at the lever
						const bool bReach = Need > FMath::Max(0.995f, ClipNeed + 0.03f) && Dist > 3.f;
						if ((Dist > LockMaxOff && (StepU[o] < 0.f || Dist > LockMaxOff * 1.2f)) || bReach) { StepU[s] = 0.f; StepFrom[s] = Held; bToe[s] = false; ++Steps; if (bReach) ++StepsReach; }
					}
				}
				else if (bHeel) { bLocked[s] = true; bToe[s] = false; Lock[s] = Fit[s] + Off[s]; }
				if (!bLocked[s] && StepU[s] < 0.f) Off[s] *= FMath::Exp(-Dt / 0.06f);
				if (!bLocked[s]) { DbgDist[s] = 0.f; DbgNeed[s] = 0.f; }
				Planted[s] = bLocked[s] && StepU[s] < 0.f;
			}
			// the pelvis: lowered to the ground under the lower foot (raised a little for a step both feet stand on), eased on a critically
			// damped spring. (A drop worked out afresh each frame from the legs' reach moved the pelvis up to 8 cm in a frame and doubled the
			// body's shake: pelvis second difference 0.50 -> 1.09 cm, zig-zag frames 89 -> 253)
			float Want = 0.f; bool bAny = false; float Low = 1e9f;
			for (int32 s = 0; s < 2; ++s) if (bG[s]) { Low = FMath::Min(Low, GZ[s]); bAny = true; }
			if (bAny) Want = FMath::Clamp(-Low, -6.f, 25.f) * FitW;
			if (bJump) { Drop = Want; DropV = 0.f; } else WY::Spring(Drop, DropV, Want, 12.f, Dt);
			bResetIn = false;
		}
		for (int32 s = 0; s < 2; ++s)
		{
			if (StepU[s] >= 0.f) { const float U = FMath::SmoothStep(0.f, 1.f, StepU[s]); LockT[s] = FMath::Lerp(StepFrom[s], Fit[s], U) + FVector(0, 0, FMath::Sin(PI * StepU[s]) * LockStepH); }
			else LockT[s] = bLocked[s] ? (bToe[s] ? LockToe[s] - Rel[s] : Lock[s]) : Fit[s] + Off[s];
		}
		// the targets: the clip's foot fitted to its ground, held where it was planted (the lock fades out at a run: the speed-matched run barely
		// slides, and a lock's catch-up steps at 4 m/s read as stumbles)
		FVector T[2];
		for (int32 s = 0; s < 2; ++s) T[s] = FMath::Lerp(Tr[s][2].GetLocation(), FMath::Lerp(Fit[s], LockT[s], LockW), FitW);
		PelT.AddToTranslation(FVector(0, 0, -Drop));
		CS.SetComponentSpaceTransform(Pelvis, PelT);
		for (int32 s = 0; s < 2; ++s) for (int32 b = 0; b < 3; ++b) Tr[s][b].AddToTranslation(FVector(0, 0, -Drop));
		for (int32 s = 0; s < 2; ++s)
		{
			const FVector Hq = Tr[s][0].GetLocation(), Kq = Tr[s][1].GetLocation(), Aq = Tr[s][2].GetLocation();
			const float L1 = (Kq - Hq).Size(), L2 = (Aq - Kq).Size();
			FTransform T0 = Tr[s][0], T1 = Tr[s][1], T2 = Tr[s][2];
			if (L1 > 1e-3f && L2 > 1e-3f && (T[s] - Aq).SizeSquared() > 0.01f)
			{
				const FVector D = T[s] - Hq; const float d = FMath::Clamp(D.Size(), FMath::Abs(L1 - L2) + 0.1f, (L1 + L2) * 0.995f); const FVector Dir = D.GetSafeNormal();
				if (!Dir.IsNearlyZero())
				{
					// the knee bends forward (the body's forward turned 8 deg out to the leg's side), never toward the clip's own knee: a clip knee
					// behind the hip-target line folds it backward (an earlier game's lesson)
					const FVector Fwd = (FwdCS + LeftCS * (s == 0 ? 0.14f : -0.14f)).GetSafeNormal();
					FVector Pole = Fwd - Dir * FVector::DotProduct(Fwd, Dir); if (Pole.SizeSquared() < 1e-4f) Pole = FVector(0, 0, 1) - Dir * Dir.Z; Pole.Normalize();
					const float a = (L1 * L1 - L2 * L2 + d * d) / (2.f * d), h = FMath::Sqrt(FMath::Max(0.f, L1 * L1 - a * a));
					const FVector K2 = Hq + Dir * a + Pole * h, A2 = Hq + Dir * d;
					const FQuat Q1 = FQuat::FindBetweenVectors(Kq - Hq, K2 - Hq), Q2 = FQuat::FindBetweenVectors(Q1.RotateVector(Aq - Kq), A2 - K2);
					T0.SetRotation((Q1 * T0.GetRotation()).GetNormalized()); T1.SetRotation((Q2 * Q1 * T1.GetRotation()).GetNormalized()); T1.SetTranslation(K2); T2.SetTranslation(A2);
				}
			}
			// the foot turned onto the surface under it (the plank's 24 deg, a crate's edge): fully while it is down, partly in the swing
			if (bG[s] && FitW > 0.001f)
			{
				const FVector N = GN[s].GetSafeNormal();
				if (N.Z > 0.5f && N.Z < 0.9995f)
				{
					const float Wt = FitW * (Planted[s] ? 1.f : 0.45f);
					const FQuat Tilt = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(FVector::UpVector, N), Wt);
					T2.SetRotation((Tilt * T2.GetRotation()).GetNormalized());
				}
			}
			CS.SetComponentSpaceTransform(Leg[s][0], T0); CS.SetComponentSpaceTransform(Leg[s][1], T1); CS.SetComponentSpaceTransform(Leg[s][2], T2);
			DrawnCS[s] = T2.GetLocation();
		}
		FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose);
	}

	/** the head turned to what he is about to work on: a share of the turn on the neck, the rest on the head, about the component's up and
	 *  the lateral axis (pitch: forward x up, so a positive angle lifts the gaze) */
	void Look(FPoseContext& Output)
	{
		if (LookW < 0.01f || Neck.GetInt() == INDEX_NONE || Head.GetInt() == INDEX_NONE) return;
		if (FMath::Abs(LookYaw) < 0.2f && FMath::Abs(LookPitch) < 0.2f) return;
		FCSPose<FCompactPose> CS; CS.InitPose(Output.Pose);
		const FVector Lat = FVector::CrossProduct(FwdCS, FVector::UpVector).GetSafeNormal();
		const FCompactPoseBoneIndex B[2] = { Neck, Head }; const float Share[2] = { 0.4f, 0.6f };
		for (int32 k = 0; k < 2; ++k)
		{
			FTransform T = CS.GetComponentSpaceTransform(B[k]);
			const FQuat Q = FQuat(FVector::UpVector, FMath::DegreesToRadians(LookYaw * Share[k] * LookW)) * FQuat(Lat, FMath::DegreesToRadians(LookPitch * Share[k] * LookW));
			T.SetRotation((Q * T.GetRotation()).GetNormalized());
			CS.SetComponentSpaceTransform(B[k], T);
		}
		FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose);
	}

	virtual bool Evaluate(FPoseContext& Output) override
	{
		if (!Idle) { Output.ResetToRefPose(); return true; }
		if (MaskN != Output.Pose.GetNumBones()) Init(Output.Pose.GetBoneContainer());
		Sample(Idle, IdleT, Output);
		float Acc = IdleW;
		for (int32 k = 0; k < UWYAnim::NG; ++k)
		{
			if (!G[k] || GW[k] <= 0.001f) continue;
			FPoseContext P(Output); Sample(G[k], GT[k], P); Acc += GW[k]; Lerp(Output, P, GW[k] / FMath::Max(Acc, 1e-4f));
		}
		// what he holds rides on the gait: the upper body only
		if (Carry && CarryW > 0.001f) { FPoseContext P(Output); Sample(Carry, 0.f, P); LerpMasked(Output, P, CarryW, Upper); }
		if (PlankCarry && PlankW > 0.001f) { FPoseContext P(Output); Sample(PlankCarry, 0.f, P); LerpMasked(Output, P, PlankW, Upper); }
		if (Balance && BalanceW > 0.001f && CarryW + PlankW < 0.1f) { FPoseContext P(Output); Sample(Balance, 0.f, P); LerpMasked(Output, P, BalanceW * 0.8f, Upper); }
		// the pushes drive with the whole body
		if (Push && PushW > 0.001f) { FPoseContext P(Output); Sample(Push, PushT, P); Lerp(Output, P, PushW); }
		if (PushLow && RollW > 0.001f) { FPoseContext P(Output); Sample(PushLow, PushT, P); Lerp(Output, P, RollW); }
		if (AirW > 0.001f && JumpUp)
		{
			FPoseContext P(Output); Sample(JumpUp, AirT, P);
			if (Fall && FallW > 0.001f) { FPoseContext Q(Output); Sample(Fall, 0.f, Q); Lerp(P, Q, FallW); }
			Lerp(Output, P, AirW);
		}
		if (Land && LandW > 0.001f) { FPoseContext P(Output); Sample(Land, LandT, P); Lerp(Output, P, LandW); }
		if (Shot && ShotW > 0.001f) { FPoseContext P(Output); Sample(Shot, ShotT, P); Lerp(Output, P, ShotW); }
		if (Stagger && StaggerW > 0.001f) { FPoseContext P(Output); Sample(Stagger, StaggerT, P); LerpMasked(Output, P, StaggerW * 0.6f, Upper); }
		Lean(Output);
		// the correctors: feet locked where they land and fitted onto the ground (before the hands: the whole-body solve then holds them there)
		if (FitW > 0.001f || FMath::Abs(StepDz) > 0.1f) Feet(Output); else { Drop = 0.f; Planted[0] = Planted[1] = false; bResetIn = true; }
		// the hands onto what he pushes, holds or pulls: the whole-body solve (Full Body IK) when the build has one, else two-bone reaches
		if (HandW[0] + HandW[1] + FootW[0] + FootW[1] > 0.001f)
		{
			FCSPose<FCompactPose> CS; CS.InitPose(Output.Pose);
			FWYLimbGoals Gl;
			for (int32 s = 0; s < 2; ++s) { Gl.Hand[s] = Comp.InverseTransformPosition(HandT[s]); Gl.Foot[s] = Comp.InverseTransformPosition(FootT[s]); Gl.HandW[s] = HandW[s]; Gl.FootW[s] = FootW[s]; }
			const bool bSolved = WYWholeBodySolve(Body, CS, Gl);
			for (int32 s = 0; s < 2 && !bSolved; ++s)
			{
				TArray<FBoneTransform> One;
				Limb(CS, Arm[s], HandT[s], HandW[s], Comp.InverseTransformVectorNoScale(ElbowDir[s]).GetSafeNormal(), One);
				if (One.Num()) { One.Sort(FCompareBoneTransformIndex()); CS.SafeSetCSBoneTransforms(One); }
			}
			FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose);
		}
		Look(Output);
		return true;
	}
};

UWYAnim::UWYAnim() { bUseMultiThreadedAnimationUpdate = false; for (int32 s = 0; s < 2; ++s) { HandT[s] = FootT[s] = FVector::ZeroVector; KneeDir[s] = FVector(0, 0, 1); ElbowDir[s] = FVector(0, 0, -1); } }
FAnimInstanceProxy* UWYAnim::CreateAnimInstanceProxy() { return new FWYAnimProxy(this); }

UAnimSequence* UWYAnim::Clip(const FString& Name)
{
	UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Chars/Hero/A_%s.A_%s"), *Name, *Name));
	if (!S) UE_LOG(LogWY, Warning, TEXT("WY_PROBLEM missing clip %s"), *Name);
	return S;
}

void UWYAnim::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	Idle = Clip(TEXT("Idle")); Keep.Add(Idle);
	// the gaits, slowest first; each at its own measured ground speed (clips.json, via WYKitData.h)
	const TCHAR* Names[NG] = { TEXT("WalkSlow"), TEXT("Walk"), TEXT("WalkFast"), TEXT("Run"), TEXT("Sprint") };
	for (int32 k = 0; k < NG; ++k)
	{
		const WYKit::FClipInfo* C = WYKit::Find(Names[k]);
		Gaits[k].Seq = Clip(Names[k]); Gaits[k].Speed = C && C->Speed > 0.f ? C->Speed * 100.f : 100.f * (k + 1); Gaits[k].Len = C ? C->Length : 1.f;
		Gaits[k].Offset = C && C->Length > 0 ? C->ContactL / C->Length : 0.f; Keep.Add(Gaits[k].Seq);
	}
	JumpUp = Clip(TEXT("JumpUp")); Fall = Clip(TEXT("Fall")); Land = Clip(TEXT("Land")); Push = Clip(TEXT("Push")); PushLow = Clip(TEXT("PushLow"));
	Carry = Clip(TEXT("Carry")); PlankCarry = Clip(TEXT("PlankCarry")); Balance = Clip(TEXT("Balance")); Stagger = Clip(TEXT("Stagger"));
	for (const TCHAR* N : { TEXT("Lift"), TEXT("Place"), TEXT("PlankLift"), TEXT("PlankPlace"), TEXT("Lever"), TEXT("StepUp"), TEXT("Cheer") }) Shots.Add(FName(N), Clip(N));
	if (const WYKit::FClipInfo* C = WYKit::Find(TEXT("Push"))) if (C->Speed > 0.f) PushPerCm = 1.f / (C->Speed * 100.f);
	if (const WYKit::FClipInfo* C = WYKit::Find(TEXT("PushLow"))) if (C->Speed > 0.f) RollPerCm = 1.f / (C->Speed * 100.f);
}

void UWYAnim::Feed(const AWYHero* H, float Dt)
{
	if (LastFrame == GFrameCounter) return;
	LastFrame = GFrameCounter;
	const FVector V = H->DrawnVel;
	const bool bGait = H->Mode == EWYMode::Walk || H->Mode == EWYMode::Idle || H->Mode == EWYMode::Carry;
	// the gait reads his speed through a critically damped spring (about 0.2 s): a one-frame blip in the movement's speed (a bot step that
	// stops him for a frame, a start at full acceleration) snapped the pose between idle, walk and run within a frame or two
	const float SRaw = bGait ? FVector2D(V.X, V.Y).Size() : 0.f;
	WY::Spring(GaitS, GaitSV, SRaw, 16.f, Dt); GaitS = FMath::Max(0.f, GaitS);
	const float S = GaitS;
	if (Idle) IdleT = FMath::Fmod(IdleT + Dt, FMath::Max(.1f, Idle->GetPlayLength()));
	// locomotion: idle -> slow walk -> walk -> brisk walk -> run -> sprint, between the two gaits whose own speeds bracket his, each played at
	// the rate that matches his speed (so a planted foot keeps still); carrying he never runs, on the plank he never hurries
	// the weights his speed asks for...
	float TW[NG] = { 0, 0, 0, 0, 0 };
	const int32 Top = H->Hold != EWYHold::None ? 2 : (H->BalanceW > 0.3f ? 1 : NG - 1);
	float IW = 0.f;
	if (S < 20.f) IW = 1.f;
	else if (S < Gaits[0].Speed) { const float A = (S - 20.f) / FMath::Max(1.f, Gaits[0].Speed - 20.f); IW = 1.f - A; TW[0] = A; }
	else
	{
		int32 k = 0; while (k < Top && S >= Gaits[k + 1].Speed) ++k;
		if (k >= Top) TW[Top] = 1.f;
		else { const float A = (S - Gaits[k].Speed) / FMath::Max(1.f, Gaits[k + 1].Speed - Gaits[k].Speed); TW[k] = 1.f - A; TW[k + 1] = A; }
	}
	// ...reached by a cross-fade of at least 0.22 s, whatever the speed does: the slow walk and the walk are 19 cm/s apart, and accelerating
	// through that band swapped one clip for the other within a frame
	{
		const float Mx = Dt / 0.22f;
		auto Approach = [Mx](float& W, float T) { W = T > W ? FMath::Min(T, W + Mx) : FMath::Max(T, W - Mx); };
		Approach(IdleW, IW); for (int32 k = 0; k < NG; ++k) Approach(GaitW[k], TW[k]);
		float Sum = IdleW; for (int32 k = 0; k < NG; ++k) Sum += GaitW[k];
		if (Sum > 1e-4f) { IdleW /= Sum; for (int32 k = 0; k < NG; ++k) GaitW[k] /= Sum; } else IdleW = 1.f;
	}
	// the cycle's rate follows his real speed (the weights follow the eased one): a planted foot then keeps pace with the ground while he speeds
	// up or slows down, and on a slow approach the slow walk plays down to a fifth of its speed (held at 0.45 its feet slid 37 cm/s)
	float F = 0.f, Ws = 0.f, Rate = 0.f;
	for (int32 k = 0; k < NG; ++k)
	{
		if (GaitW[k] <= 0.f || !Gaits[k].Seq) continue;
		const float R = FMath::Clamp(SRaw / FMath::Max(Gaits[k].Speed, 1.f), 0.2f, 1.45f);
		F += GaitW[k] * R / Gaits[k].Len; Ws += GaitW[k]; Rate += GaitW[k] * R;
	}
	if (Ws > 0.f) { F /= Ws; Rate /= Ws; }
	Phase = FMath::Fmod(Phase + F * Dt, 1.f);
	for (int32 k = 0; k < NG; ++k) GaitT[k] = FMath::Fmod(Phase + Gaits[k].Offset, 1.f) * Gaits[k].Len;
	LogRate = Rate;
	auto Ease = [Dt](float& W, float Want, float In, float Out) { W = Want > W ? FMath::Min(Want, W + Dt / In) : FMath::Max(Want, W - Dt / Out); };
	const bool bAir = H->Mode == EWYMode::Air;
	Ease(AirW, bAir ? 1.f : 0.f, .12f, .10f);
	if (bAir) { AirT = FMath::Min(AirT + Dt, JumpUp ? JumpUp->GetPlayLength() - .01f : 1.f); FallW = FMath::Clamp(-V.Z / 450.f, 0.f, 1.f); } else AirT = 0.f;
	const bool bLand = H->LandT < 0.42f && (H->Mode == EWYMode::Walk || H->Mode == EWYMode::Idle);
	Ease(LandW, bLand ? FMath::Clamp(H->LandSpeed / 600.f, 0.2f, 0.7f) * (1.f - H->LandT / 0.42f) : 0.f, .05f, .14f);
	LandT = Land ? FMath::Min(H->LandT, Land->GetPlayLength() - .01f) : 0.f;
	// the pushes: their stride cycle on the distance he drives (the cycle's planted foot then keeps still on the ground)
	const float Ps = FVector2D(V.X, V.Y).Size();
	if (H->PushW + H->RollW < 0.01f && PushW + RollW < 0.01f) PushT = 0.f;
	Ease(PushW, H->PushW, .25f, .3f); Ease(RollW, H->RollW, .25f, .3f);
	if (Push) PushT = FMath::Fmod(PushT + Dt * Ps * (H->Mode == EWYMode::Roll ? RollPerCm : PushPerCm), Push->GetPlayLength());
	CarryW = H->CarryW; PlankW = H->PlankW; BalanceW = H->BalanceW;
	// the one-shot on the action's clock
	const TCHAR* ShotName = nullptr; float ShotClock = H->ActionT;
	if (H->Mode == EWYMode::Lift) ShotName = H->Hold == EWYHold::Plank ? TEXT("PlankLift") : TEXT("Lift");
	else if (H->Mode == EWYMode::Place) ShotName = H->Hold == EWYHold::Plank || H->ActionLen > 2.f ? TEXT("PlankPlace") : TEXT("Place");
	else if (H->Mode == EWYMode::Lever) ShotName = TEXT("Lever");
	else if (H->Mode == EWYMode::StepUp) ShotName = TEXT("StepUp");
	else if (H->CheerT >= 0.f && H->CheerT < H->CheerLen) { ShotName = TEXT("Cheer"); ShotClock = H->CheerFrom + H->CheerT; }
	if (ShotName) { if (const TObjectPtr<UAnimSequence>* Sq = Shots.Find(FName(ShotName))) Shot = *Sq; ShotT = Shot ? FMath::Min(ShotClock, Shot->GetPlayLength() - .01f) : 0.f; }
	// the cheer eases in and out over its own length (it is cut from a longer take)
	const float ShotWant = !ShotName ? 0.f : (FCString::Strcmp(ShotName, TEXT("Cheer")) == 0 ? FMath::Clamp(FMath::Min(H->CheerT / 0.35f, (H->CheerLen - H->CheerT) / 0.6f), 0.f, 1.f) : 1.f);
	Ease(ShotW, ShotWant, .12f, .28f);
	const bool bStag = H->StaggerT < 0.6f;
	Ease(StaggerW, bStag ? 1.f : 0.f, .06f, .3f); if (bStag) StaggerT = H->StaggerT;
	// lean into acceleration and turns
	const FVector Acc = (V - PrevV) / FMath::Max(Dt, 1e-3f); PrevV = V;
	const FVector Fw = FRotator(0, H->Facing, 0).Vector(), Rt = FRotator(0, H->Facing + 90.f, 0).Vector();
	const float Ground = (H->Mode == EWYMode::Walk || H->Mode == EWYMode::Carry) && !WY::Has(TEXT("wynolean")) ? 1.f : 0.f;
	WY::Spring(LeanFwd, LeanFwdV, Ground * FMath::Clamp(FVector::DotProduct(Acc, Fw) / 120.f, -6.f, 8.f) + Ground * FMath::Clamp(S / 120.f, 0.f, 4.f), 9.f, Dt);
	WY::Spring(LeanSide, LeanSideV, Ground * FMath::Clamp(FVector::DotProduct(Acc, Rt) / 160.f, -7.f, 7.f), 9.f, Dt);
	// IK targets
	for (int32 s = 0; s < 2; ++s) { HandT[s] = H->HandT[s]; HandW[s] = H->HandW[s]; ElbowDir[s] = H->ElbowDir[s]; FootW[s] = 0.f; }

	// ---- the correctors' inputs: where the component is (this frame and last), and the ground under each foot
	const USkeletalMeshComponent* Sk = H->GetMesh();
	if (Sk)
	{
		const FTransform Cur = Sk->GetComponentTransform();
		if (!bHaveCT) { NowCT = Cur; bHaveCT = true; bFeetReset = true; }
		PrevCT = NowCT; NowCT = Cur;          // the proxy carries each locked foot through this frame's move of the component
		// on his feet: walking, or in a custom mode (push, roll, an action), which the movement component does not count as "on the ground"
		const UCharacterMovementComponent* Mv = H->GetCharacterMovement();
		const bool bFit = H->Mode != EWYMode::Air && H->Mode != EWYMode::StepUp && (H->bGrounded || (Mv && Mv->MovementMode == MOVE_Custom)) && !WY::Has(TEXT("wynofeet"));
		const float Was = FootFitW;
		Ease(FootFitW, bFit ? 1.f : 0.f, .15f, .08f);
		if (Was <= 0.001f && FootFitW > 0.f) bFeetReset = true;          // back on the ground: the locks start afresh
		FootLockW = WY::Has(TEXT("wynolock")) ? 0.f : 1.f - WY::Smooth(200.f, 300.f, S);
		StepDzW = H->Mode == EWYMode::StepUp ? (H->GetActorLocation().Z - H->StepFromZ) * ShotW : 0.f;
		const UWorld* W = H->GetWorld();
		FCollisionQueryParams Q(SCENE_QUERY_STAT(WYFootGround), false, H);
		if (H->Held) Q.AddIgnoredComponent(H->Held.Get());
		if (H->Pushed) Q.AddIgnoredComponent(H->Pushed.Get());
		const TCHAR* FootBone[2] = { TEXT("L_Foot"), TEXT("R_Foot") };
		for (int32 s = 0; s < 2; ++s)
		{
			bool bHit = false; float Gz = GroundZ[s]; FVector Gn = FVector::UpVector;
			// walking up the plank, each foot stands on its top face (a plane through it), not on whatever a trace finds: the board is 30 cm
			// wide, and a trace past its edge found the yard 70 cm below, so that foot's ground jumped and the knee popped 30 cm in a frame
			const UWYCharMove* WM = Cast<UWYCharMove>(H->GetCharacterMovement());
			const UStaticMeshComponent* Pk = H->Set ? H->Set->Plank.Get() : nullptr;
			if (W && FootFitW > 0.f && WM && WM->bOnPlank && Pk)
			{
				const FVector A = H->BoneW(FootBone[s]); const FTransform PT = Pk->GetComponentTransform();
				const FVector Up = PT.GetUnitAxis(EAxis::Z), Ax = PT.GetUnitAxis(EAxis::X);
				const FVector Face = PT.GetLocation() + Up * (WYKit::PropSize(TEXT("SM_Plank")).Z * 0.5f);
				const float U = FVector::DotProduct(A - Face, Ax);
				if (Up.Z > 0.5f && FMath::Abs(U) < WYKit::PropSize(TEXT("SM_Plank")).X * 0.5f - 4.f)
				{
					const float Z = Face.Z - (Up.X * (A.X - Face.X) + Up.Y * (A.Y - Face.Y)) / Up.Z;
					bHit = true; GroundWorldZ[s] = Z;
					Gz = FMath::Clamp(Z - NowCT.GetLocation().Z, -30.f, 40.f);
					Gn = NowCT.InverseTransformVectorNoScale(Up);
				}
			}
			if (W && FootFitW > 0.f && !bHit)
			{
				const FVector A = H->BoneW(FootBone[s]);
				FHitResult Hit;
				// from above the knee down past the sole; the first upward-facing surface below the start (a start inside a prop is ignored)
				if (W->LineTraceSingleByChannel(Hit, FVector(A.X, A.Y, A.Z + 45.f), FVector(A.X, A.Y, A.Z - 70.f), ECC_Visibility, Q) && !Hit.bStartPenetrating && Hit.ImpactNormal.Z > 0.5f)
				{
					bHit = true; GroundWorldZ[s] = Hit.ImpactPoint.Z;
					Gz = FMath::Clamp(Hit.ImpactPoint.Z - NowCT.GetLocation().Z, -30.f, 40.f);
					Gn = NowCT.InverseTransformVectorNoScale(Hit.ImpactNormal);
				}
			}
			if (bHit && !bGround[s]) { GroundZ[s] = Gz; GroundZV[s] = 0.f; }
			if (bHit) { WY::Spring(GroundZ[s], GroundZV[s], Gz, 30.f, Dt); GroundN[s] = FMath::Lerp(GroundN[s], Gn, FMath::Min(1.f, Dt * 18.f)).GetSafeNormal(); }
			bGround[s] = bHit;
		}
	}
	// ---- the head: turned to what he is about to work on (yaw and pitch in his own frame, eased, within a comfortable range)
	{
		float Yw = 0.f, Pt = 0.f; const float Want = H->LookWant;
		if (Want > 0.01f)
		{
			const FVector Hd = H->BoneW(TEXT("Head")); const FVector D = H->LookAt - Hd;
			Yw = FMath::Clamp(FMath::FindDeltaAngleDegrees(H->Facing, FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X))), -65.f, 65.f);
			Pt = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(D.Z, FMath::Max(1.f, FVector2D(D.X, D.Y).Size()))), -35.f, 28.f);
			// a look behind him is not worth the strain: past 100 deg he only glances
			if (FMath::Abs(FMath::FindDeltaAngleDegrees(H->Facing, FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)))) > 100.f) Yw *= 0.4f;
		}
		WY::Spring(LookYaw, LookYawV, Yw, 6.f, Dt); WY::Spring(LookPitch, LookPitchV, Pt, 6.f, Dt);
		Ease(LookW, Want, .4f, .5f);
	}
}

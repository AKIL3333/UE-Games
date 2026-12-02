// pbik_arm_direct.cpp -- EXCERPT (not a standalone file): Epic's PBIK solver (the solver behind Control Rig's Full Body IK node)
// called directly from a code-only anim instance proxy, with no Control Rig asset. A first-person right arm on a Bip01-style rig
// reaches its hand goal with shoulder, elbow, forearm and wrist sharing the work inside joint limits measured on the rig.
//   Build.cs:  PublicDependencyModuleNames += "PBIK"        Include:  #include "Core/PBIKSolver.h"
//   Members:   FPBIKSolver ArmSolver; int32 ArmSolverIdx[4], ArmIdx[4], ArmBones = -1; bool bArmOk = false; int32 FbikMode = 0;
//   Inputs:    In.ArmGoal (world transform for the hand bone), In.ArmGoalW (0..1 reach weight), CompT (component transform)
//   Chain[3][0..2] = compact indices of upper arm, forearm, hand (resolved by name elsewhere; resolve EVERY rig name set you use).
//   SwitchF(name, default) = your helper reading a float command-line switch (dev: -fbikdebug=1 no limits, 4 log the solve).
// See references/pbik-direct.md: no elbow effector; the elbow is a one-way hinge whose sense is read from the first pose; the
// hand's roll comes from forearm twist, not the wrist.

// The first-person right arm by Full Body IK (Epic's PBIK solver, the one behind Control Rig's Full Body IK node): the hand bone is
// taken to ArmGoal (its place and its turn, from what the hand does or what it holds), and the shoulder, elbow, forearm and wrist
// share the work within joint limits measured on this rig: the clavicle stays put (the solve's root), the upper arm is free but a
// little stiff, the elbow is a hinge about the forearm's local Z that bends one way only (from straight to 145 degrees, never back
// past straight), the forearm turns about its own length up to 90 degrees each way (the hand's roll comes from there, not the
// wrist), and the wrist bends 70 degrees and tilts 25, without twisting. (Before: a two-bone solve with the hand's aim and roll
// clamped to 50 and 100 degrees: what the hand could not reach it held twisted.)
void FMyAnimProxy::ArmFBIK(FCompactPose& Pose)
{
	const FBoneContainer& BC = Pose.GetBoneContainer();
	EnsureChains(BC);
	if (Chain[3][0] < 0 || Chain[3][1] < 0 || Chain[3][2] < 0) return;
	FCSPose<FCompactPose> CS; CS.InitPose(Pose);
	if (ArmBones != int32(BC.GetCompactPoseNumBones()))
	{
		ArmBones = BC.GetCompactPoseNumBones(); bArmOk = false;
		const int32 Ci = BC.GetPoseBoneIndexForBoneName(FName(TEXT("Bip01-R-Clavicle")));
		ArmIdx[0] = Ci == INDEX_NONE ? -1 : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Ci)).GetInt();
		ArmIdx[1] = Chain[3][0]; ArmIdx[2] = Chain[3][1]; ArmIdx[3] = Chain[3][2];
		if (ArmIdx[0] < 0) return;
		ArmSolver = FPBIKSolver();
		static const TCHAR* Names[4] = { TEXT("Bip01-R-Clavicle"), TEXT("Bip01-R-UpperArm"), TEXT("Bip01-R-Forearm"), TEXT("Bip01-R-Hand") };
		for (int32 k = 0; k < 4; ++k)
		{
			const FTransform X = CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[k]));
			ArmSolverIdx[k] = ArmSolver.AddBone(FName(Names[k]), k == 0 ? -1 : ArmSolverIdx[k - 1], X.GetLocation(), X.GetRotation(), k == 0);
		}
		ArmSolver.AddEffector(FName(Names[3]));
		if (!ArmSolver.Initialize()) { UE_LOG(LogTemp, Warning, TEXT("FBIK init failed")); return; }
		// the elbow's bend in this first pose (against the reference pose's straight arm) gives the hinge's sense
		const FQuat RefLocal = BC.GetRefPoseTransform(FCompactPoseBoneIndex(ArmIdx[2])).GetRotation(), NowLocal = Pose[FCompactPoseBoneIndex(ArmIdx[2])].GetRotation();
		const FRotator Bend = (RefLocal.Inverse() * NowLocal).Rotator();
		const float Sense = Bend.Yaw >= 0.f ? 1.f : -1.f, Bent = FMath::Abs(Bend.Yaw);      // (FRotator Yaw: about local Z)
		using PBIK::ELimitType;
		const int32 Mode = int32(SwitchF(TEXT("fbikdebug"), 0.f));      // (dev: 1 no joint limits, 2 no elbow pull, 4 log the solve)
		FbikMode = Mode;
		if (Mode & 1) { bArmOk = true; UE_LOG(LogTemp, Log, TEXT("FBIK ready (no limits)")); return; }
		if (PBIK::FBoneSettings* U = ArmSolver.GetBoneSettings(ArmSolverIdx[1])) { U->RotationStiffness = 0.15f; }
		if (PBIK::FBoneSettings* F = ArmSolver.GetBoneSettings(ArmSolverIdx[2]))
		{
			F->X = ELimitType::Limited; F->MinX = -90.f; F->MaxX = 90.f;
			F->Y = ELimitType::Locked;
			F->Z = ELimitType::Limited;
			if (Sense > 0.f) { F->MinZ = -Bent; F->MaxZ = 145.f - Bent; } else { F->MinZ = -(145.f - Bent); F->MaxZ = Bent; }
			F->bUsePreferredAngles = true; F->PreferredAngles = FRotator(0.f, 35.f * Sense, 0.f);
		}
		if (PBIK::FBoneSettings* Hh = ArmSolver.GetBoneSettings(ArmSolverIdx[3]))
		{
			Hh->X = ELimitType::Locked;
			Hh->Y = ELimitType::Limited; Hh->MinY = -25.f; Hh->MaxY = 25.f;
			Hh->Z = ELimitType::Limited; Hh->MinZ = -70.f; Hh->MaxZ = 70.f;
		}
		bArmOk = true;
		UE_LOG(LogTemp, Log, TEXT("FBIK ready: elbow bent %.1f deg (sense %.0f)"), Bent, Sense);
	}
	if (!bArmOk) return;
	for (int32 k = 0; k < 4; ++k) ArmSolver.SetBoneTransform(ArmSolverIdx[k], CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[k])));
	const float W = FMath::Clamp(In.ArmGoalW, 0.f, 1.f);
	PBIK::FEffectorSettings E; E.PositionAlpha = W; E.RotationAlpha = W; E.StrengthAlpha = 1.f; E.PullChainAlpha = 1.f; E.PinRotation = 1.f;
	const FVector GoalP = CompT.InverseTransformPosition(In.ArmGoal.GetLocation());
	const FQuat GoalQ = (CompT.GetRotation().Inverse() * In.ArmGoal.GetRotation()).GetNormalized();
	ArmSolver.SetEffectorGoal(0, GoalP, GoalQ, E);
	// (no elbow effector: a second effector on the elbow, even at no pull, pinned it where it hung and the hand fell 30-40 cm short)
	FPBIKSolverSettings St; St.Iterations = 30; St.RootBehavior = EPBIKRootBehavior::PinToInput; St.bAllowStretch = false; St.MaxAngle = 30.f;
	ArmSolver.Solve(St);
	if (FbikMode & 4)
	{
		static int32 Dn = 0;
		FTransform Hx; ArmSolver.GetBoneGlobalTransform(ArmSolverIdx[3], Hx);
		if ((++Dn % 30) == 0) UE_LOG(LogTemp, Log, TEXT("FBIK_DBG solved-goal %.2f cm  start-goal %.2f  goal %s  hand %s"), float(FVector::Dist(Hx.GetLocation(), GoalP)), float(FVector::Dist(CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[3])).GetLocation(), GoalP)), *GoalP.ToString(), *Hx.GetLocation().ToString());
	}
	TArray<FBoneTransform> Out;
	for (int32 k = 1; k < 4; ++k)
	{
		FTransform X; ArmSolver.GetBoneGlobalTransform(ArmSolverIdx[k], X);
		FTransform Was = CS.GetComponentSpaceTransform(FCompactPoseBoneIndex(ArmIdx[k]));
		Was.SetLocation(X.GetLocation()); Was.SetRotation(X.GetRotation().GetNormalized());
		Out.Add(FBoneTransform(FCompactPoseBoneIndex(ArmIdx[k]), Was));
	}
	CS.LocalBlendCSBoneTransforms(Out, 1.f);
	FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Pose);
}

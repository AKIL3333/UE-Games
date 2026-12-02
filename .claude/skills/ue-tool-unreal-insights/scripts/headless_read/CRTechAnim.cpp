#include "CRTechAnim.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Animation/AnimNodeBase.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"

static float CRSmooth(float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (U * (6.f * U - 15.f) + 10.f); }

void FCRTechProxy::PreUpdate(UAnimInstance* I, float Dt)
{
	FAnimInstanceProxy::PreUpdate(I, Dt);
	const UCRTechAnim* A = CastChecked<UCRTechAnim>(I);
	Twist = A->Twist; TwistBones = A->TwistBones; TwistW = A->TwistW;
	UAnimSequence* W = A->Want.Get();
	if (W && W != Clip[0])
	{
		Clip[1] = Clip[0]; Time[1] = Time[0]; bLoop[1] = bLoop[0]; Marker[1] = Marker[0]; Dtr[1] = Dtr[0];
		Clip[0] = W; Time[0] = 0.f; bLoop[0] = A->bWantLoop; Marker[0] = FMarkerTickRecord(); Dtr[0] = FDeltaTimeRecord();
		Blend = Clip[1] ? 0.f : 1.f;
	}
	else Blend = FMath::Min(1.f, Blend + Dt / BlendSecs);
	if (Blend >= 1.f) Clip[1] = nullptr;
}

void FCRTechProxy::UpdateAnimationNode(const FAnimationUpdateContext& Ctx)
{
	// one tick record per live clip: the base ticks their times and Animation Insights traces the weights
	const float W = CRSmooth(Blend);
	for (int32 k = 0; k < 2; ++k)
	{
		if (!Clip[k]) continue;
		FAnimGroupInstance* Group = nullptr;
		FAnimTickRecord& R = CreateUninitializedTickRecord(Group, NAME_None);
		MakeSequenceTickRecord(R, Clip[k], bLoop[k], 1.f, k == 0 ? W : 1.f - W, Time[k], Marker[k]);
		R.DeltaTimeRecord = &Dtr[k];   // the sequence tick asserts on it
	}
}

bool FCRTechProxy::Evaluate(FPoseContext& Out)
{
	if (!Clip[0]) { Out.ResetToRefPose(); return true; }
	auto Sample = [this](int32 k, FPoseContext& P) { FAnimationPoseData D(P); Clip[k]->GetAnimationPose(D, FAnimExtractContext((double)Time[k], false, Dtr[k], bLoop[k])); };
	if (Clip[1] && Blend < 1.f)
	{
		FPoseContext A(this), B(this); Sample(0, A); Sample(1, B);
		FAnimationPoseData Ad(A), Bd(B), Od(Out);
		FAnimationRuntime::BlendTwoPosesTogether(Ad, Bd, CRSmooth(Blend), Od);
	}
	else Sample(0, Out);
	if (FMath::Abs(Twist) > .01f && TwistBones.Num())
	{
		// rotate each spine/neck/head bone about the component up axis by its share: L' = P^-1 * Yaw * P * L (P = the parent
		// component-space rotation before the twist), so the shares add up toward the head and the legs keep the clip pose
		FCompactPose& Pose = Out.Pose; const FBoneContainer& Bc = Pose.GetBoneContainer();
		TArray<FQuat> Cs; Cs.SetNum(Pose.GetNumBones());
		for (FCompactPoseBoneIndex i : Pose.ForEachBoneIndex())
		{
			const FCompactPoseBoneIndex P = Bc.GetParentBoneIndex(i);
			Cs[i.GetInt()] = P.IsValid() ? Cs[P.GetInt()] * Pose[i].GetRotation() : Pose[i].GetRotation();
		}
		for (int32 k = 0; k < TwistBones.Num(); ++k)
		{
			const FCompactPoseBoneIndex c = Bc.MakeCompactPoseIndex(FMeshPoseBoneIndex(TwistBones[k]));
			if (!c.IsValid()) continue;
			const FCompactPoseBoneIndex P = Bc.GetParentBoneIndex(c);
			const FQuat Qp = P.IsValid() ? Cs[P.GetInt()] : FQuat::Identity, Y(FVector::UpVector, FMath::DegreesToRadians(Twist * TwistW[k]));
			Pose[c].SetRotation((Qp.Inverse() * Y * Qp * Pose[c].GetRotation()).GetNormalized());
		}
	}
	return true;
}

// ---------------------------------------------------------------- headless trace readers (editor only)
#if WITH_EDITOR
#include "TraceServices/ITraceServicesModule.h"
#include "TraceServices/AnalysisService.h"
#include "TraceServices/Model/AnalysisSession.h"
#include "Common/ProviderLock.h"
#include "IAnimationProvider.h"
#include "IGameplayProvider.h"
#include "ChaosVDModule.h"
#include "TraceSessionsManager.h"
#include "Trace/ChaosVDTraceProvider.h"
#include "ChaosVDRecording.h"
#include "DataWrappers/ChaosVDParticleDataWrapper.h"
#include "Modules/ModuleManager.h"

FString UCRTraceRead::ReadAnim(const FString& Trace, const FString& OutCsv)
{
	FModuleManager::Get().LoadModule("GameplayInsights");
	ITraceServicesModule& Ts = FModuleManager::LoadModuleChecked<ITraceServicesModule>("TraceServices");
	TSharedPtr<const TraceServices::IAnalysisSession> S = Ts.GetAnalysisService()->Analyze(*Trace);
	if (!S) return TEXT("ANIM_FAIL no session");
	TraceServices::FAnalysisSessionReadScope Rs(*S);
	const IAnimationProvider* Ap = S->ReadProvider<IAnimationProvider>(FName("AnimationProvider"));
	const IGameplayProvider* Gp = S->ReadProvider<IGameplayProvider>(FName("GameplayProvider"));
	if (!Ap) return TEXT("ANIM_FAIL no AnimationProvider (GameplayInsights plugin off?)");
	TraceServices::FProviderReadScopeLock ApLock(*Ap);   // each provider has its own read lock besides the session one
	TOptional<TraceServices::FProviderReadScopeLock> GpLock; if (Gp) GpLock.Emplace(*Gp);
	TArray<FString> L; L.Add(TEXT("kind,comp,frame,time,yaw,a,b,c"));
	int32 Poses = 0, Ticks = 0;
	// P rows: world positions of every bone, x y z joined by ; in column a
	Ap->EnumerateSkeletalMeshPoseTimelines([&](uint64 Id, const IAnimationProvider::SkeletalMeshPoseTimeline& Tl)
	{
		for (uint64 e = 0; e < Tl.GetEventCount(); ++e)
		{
			const FSkeletalMeshPoseMessage& M = Tl.GetEvent(e);
			const FSkeletalMeshInfo* Mi = Ap->FindSkeletalMeshInfo(M.MeshId); if (!Mi) continue;
			FTransform C2W; TArray<FTransform> Tr; Ap->GetSkeletalMeshComponentSpacePose(M, *Mi, C2W, Tr);
			FString B; B.Reserve(Tr.Num() * 24);
			for (const FTransform& T : Tr) { const FVector W = C2W.TransformPosition(T.GetLocation()); B += FString::Printf(TEXT("%.2f %.2f %.2f;"), W.X, W.Y, W.Z); }
			L.Add(FString::Printf(TEXT("P,%llu,%u,%.5f,%.3f,%s,,"), Id, M.FrameCounter, M.RecordingTime, C2W.Rotator().Yaw, *B)); ++Poses;
		}
	});
	// T rows: every anim instance tick records (asset, blend weight, playback time); the instance outer is the component
	if (Gp) Gp->EnumerateObjects([&](const FObjectInfo& O)
	{
		const uint64 Id = O.GetId().GetMainId();
		Ap->ReadTickRecordTimeline(Id, [&](const IAnimationProvider::TickRecordTimeline& Tl)
		{
			for (uint64 e = 0; e < Tl.GetEventCount(); ++e)
			{
				const FTickRecordMessage& M = Tl.GetEvent(e);
				const FObjectInfo* A = Gp->FindObjectInfo(M.AssetId);
				L.Add(FString::Printf(TEXT("T,%llu,%u,%.5f,0,%s,%.4f,%.4f"), O.GetOuterId().GetMainId(), M.FrameCounter, M.RecordingTime, A && A->Name ? A->Name : TEXT("?"), M.BlendWeight, M.PlaybackTime)); ++Ticks;
			}
		});
	});
	FFileHelper::SaveStringArrayToFile(L, *OutCsv);
	return FString::Printf(TEXT("ANIM_OK poses=%d ticks=%d -> %s"), Poses, Ticks, *OutCsv);
}

FString UCRTraceRead::ReadCvd(const FString& Trace, const FString& OutCsv)
{
	TSharedPtr<UE::TraceBasedDebuggers::FTraceSessionsManager>& M = FChaosVDModule::Get().GetTraceSessionsManager();
	if (!M) return TEXT("CVD_FAIL no trace sessions manager");
	const FString Name = M->LoadTraceFile(Trace);
	TSharedPtr<const TraceServices::IAnalysisSession> S = M->GetSession(Name);
	if (!S) return TEXT("CVD_FAIL no session for ") + Name;
	for (int32 i = 0; i < 6000 && !S->IsAnalysisComplete(); ++i) FPlatformProcess::Sleep(.05f);   // the analysis runs on its own thread
	TraceServices::FAnalysisSessionReadScope Rs(*S);
	const FChaosVDTraceProvider* P = S->ReadProvider<FChaosVDTraceProvider>(FChaosVDTraceProvider::ProviderName);
	TSharedPtr<FChaosVDRecording> Rec = P ? P->GetRecordingForSession() : nullptr;
	if (!Rec) return TEXT("CVD_FAIL no recording in ") + Name;
	TArray<FString> L; L.Add(TEXT("solver,frame,internal,stage,start_s,particle,name,x,y,z,vx,vy,vz,wx,wy,wz,state,midphases"));
	int32 Rows = 0, Frames = 0;
	{
		FReadScopeLock Lock(Rec->GetRecordingDataLock());
		for (const TPair<int32, TArray<FChaosVDSolverFrameData>>& Sv : Rec->GetAvailableSolvers_AssumesLocked())
			for (int32 f = 0; f < Sv.Value.Num(); ++f, ++Frames)
			{
				const FChaosVDSolverFrameData& F = Sv.Value[f];
				for (const FChaosVDFrameStageData& St : F.SolverSteps)
					for (const TSharedPtr<FChaosVDParticleDataWrapper>& Pp : St.RecordedParticlesData)
					{
						if (!Pp || !Pp->ParticleVelocities.HasValidData()) continue;      // statics carry no velocities
						const FVector X = Pp->ParticlePositionRotation.MX, V = Pp->ParticleVelocities.MV, W = Pp->ParticleVelocities.MW;
						const TArray<TSharedPtr<FChaosVDParticlePairMidPhase>>* Mp = St.RecordedMidPhasesByParticleID.Find(Pp->ParticleIndex);
						L.Add(FString::Printf(TEXT("%d,%d,%d,%s,%.5f,%d,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.4f,%.4f,%.4f,%d,%d"), Sv.Key, f, F.InternalFrameNumber, *St.StepName.Replace(TEXT(","), TEXT(";")),
							F.StartTime, Pp->ParticleIndex, *Pp->GetDebugName().Replace(TEXT(","), TEXT(";")), X.X, X.Y, X.Z, V.X, V.Y, V.Z, W.X, W.Y, W.Z,
							Pp->ParticleDynamicsMisc.HasValidData() ? (int32)Pp->ParticleDynamicsMisc.MObjectState : -1, Mp ? Mp->Num() : 0)); ++Rows;
					}
			}
	}
	FFileHelper::SaveStringArrayToFile(L, *OutCsv);
	return FString::Printf(TEXT("CVD_OK solver_frames=%d rows=%d -> %s"), Frames, Rows, *OutCsv);
}
#else
FString UCRTraceRead::ReadAnim(const FString&, const FString&) { return TEXT("ANIM_FAIL editor only"); }
FString UCRTraceRead::ReadCvd(const FString&, const FString&) { return TEXT("CVD_FAIL editor only"); }
#endif

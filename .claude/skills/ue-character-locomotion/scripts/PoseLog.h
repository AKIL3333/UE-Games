// PoseLog.h -- writes <clip prefix>_pose.csv, the log scripts/motion_checks.py reads (and run_all.sh's motion row).
// Header-only, engine modules only (Engine, Core); any rig: you name its bones. Copy it into the game's Source/<Name>/.
//
//   FPoseLog Pose;                                                     // beside the FFilmRecorder
//   Pose.Begin(Prefix);                                                // the same prefix as Film.Begin
//   Pose.Add(TEXT("hero"), Hero->GetMesh())                            // one per moving character or animal
//       .Foot(TEXT("foot_l"), TEXT("foot_l")).Foot(TEXT("foot_r"), TEXT("foot_r"))   // label, the rig's bone
//       .Point(TEXT("pelvis"), TEXT("pelvis")).Point(TEXT("head"), TEXT("head"))
//       .PlantedBy([Hero](int32 Foot) { return Hero->IsFootLocked(Foot); });        // optional: the foot lock's flag
//   Pose.Frame(Film.FrameIndex(), Elapsed);                            // every filmed frame, BEFORE Film.Frame()
//   Pose.End();                                                        // with Film.End()
//
// Columns (centimetres, degrees, seconds; UE world axes): frame,t,actor,yaw,root_x,root_y,root_z, then <label>_x/_y/_z per
// point, and per foot <label>_gz (the ground under it, by a trace that ignores the actor), <label>_sole (how far the bone
// sits above the sole when standing, so a foot BONE does not read as floating: the bone's rest-pose height above the
// mesh's origin, where an imported character stands, or above its lowest point when that is lower, as on a mesh whose
// origin is at the pelvis; SoleOf() overrides it) and, with PlantedBy, <label>_planted.
// yaw is the DRAWN facing: the mesh's yaw plus the offset between the actor and its mesh when Add() was called (most
// imported meshes sit at -90 in their actor). A drawn body that turns away from where it travels then shows as crab.
// Use the same labels on every actor of one kind (foot_l, foot_r; paw_fl, paw_fr, paw_bl, paw_br; pelvis, head, chest).
// Labels missing on an actor are left empty; motion_checks.py reads each actor's own points.
#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

class FPoseLog
{
public:
	struct FActor
	{
		FString Name;
		TWeakObjectPtr<USkeletalMeshComponent> Mesh;
		TArray<TPair<FString, FName>> Feet, Points;
		TArray<float> Sole;
		TFunction<bool(int32)> Planted;
		float YawOffset = 0.f;

		FActor& Foot(const FString& Label, FName Bone) { Feet.Add({Label, Bone}); Sole.Add(RestSole(Bone)); return *this; }
		FActor& Point(const FString& Label, FName Bone) { Points.Add({Label, Bone}); return *this; }
		FActor& PlantedBy(TFunction<bool(int32)> Fn) { Planted = MoveTemp(Fn); return *this; }
		// Override the measured sole height (cm) of foot I, e.g. for a rig whose rest pose is not standing on its soles.
		FActor& SoleOf(int32 I, float Cm) { if (Sole.IsValidIndex(I)) Sole[I] = Cm; return *this; }

		float RestSole(FName Bone) const
		{
			const USkeletalMeshComponent* M = Mesh.Get();
			const USkeletalMesh* SM = M ? M->GetSkeletalMeshAsset() : nullptr;
			if (!SM || SM->GetRefSkeleton().FindBoneIndex(Bone) == INDEX_NONE) return 0.f;
			// Measured from the origin, not the lowest vertex: a body whose feet are a separate shoes mesh has its lowest
			// vertex at the ankle (16 cm up on one test body), which put the sole above the bone.
			const float BoneZ = SM->GetComposedRefPoseMatrix(Bone).GetOrigin().Z;
			const float LowZ = FMath::Min(0.f, (float)SM->GetImportedBounds().GetBox().Min.Z);
			return FMath::Max(0.f, (BoneZ - LowZ) * M->GetComponentScale().Z);
		}
	};

	bool Begin(const FString& Prefix)
	{
		Path = Prefix + TEXT("_pose.csv");
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(Path), true);
		IFileManager::Get().Delete(*Path, false, true, true);
		Buffer.Reset(); bHeader = false; bActive = true; Rows = 0;
		return true;
	}

	FActor& Add(const FString& Name, USkeletalMeshComponent* Mesh)
	{
		FActor& A = Actors.AddDefaulted_GetRef();
		A.Name = Name; A.Mesh = Mesh;
		if (Mesh && Mesh->GetOwner()) A.YawOffset = Mesh->GetOwner()->GetActorRotation().Yaw - Mesh->GetComponentRotation().Yaw;
		return A;
	}

	void Frame(int32 FrameIndex, double Seconds)
	{
		if (!bActive || Actors.Num() == 0) return;
		if (!bHeader) WriteHeader();
		for (const FActor& A : Actors)
		{
			const USkeletalMeshComponent* M = A.Mesh.Get();
			if (!M || !M->GetOwner()) continue;
			const FVector Root = M->GetOwner()->GetActorLocation();
			FString L = FString::Printf(TEXT("%d,%.4f,%s,%.2f,%.2f,%.2f,%.2f"), FrameIndex, Seconds, *A.Name,
				FRotator::NormalizeAxis(M->GetComponentRotation().Yaw + A.YawOffset), Root.X, Root.Y, Root.Z);
			for (const FString& Label : Labels)
			{
				const int32 Fi = A.Feet.IndexOfByPredicate([&](const TPair<FString, FName>& P) { return P.Key == Label; });
				const int32 Pi = A.Points.IndexOfByPredicate([&](const TPair<FString, FName>& P) { return P.Key == Label; });
				const bool bFootLabel = FootLabels.Contains(Label);
				if (Fi == INDEX_NONE && Pi == INDEX_NONE) { L += bFootLabel ? (bPlantedCol ? TEXT(",,,,,,") : TEXT(",,,,,")) : TEXT(",,,"); continue; }
				const FName Bone = Fi != INDEX_NONE ? A.Feet[Fi].Value : A.Points[Pi].Value;
				const FVector P = M->GetSocketLocation(Bone);
				L += FString::Printf(TEXT(",%.2f,%.2f,%.2f"), P.X, P.Y, P.Z);
				if (!bFootLabel) continue;
				if (Fi == INDEX_NONE) { L += bPlantedCol ? TEXT(",,,") : TEXT(",,"); continue; }
				const TOptional<float> G = GroundZ(M->GetWorld(), M->GetOwner(), P);
				L += (G.IsSet() ? FString::Printf(TEXT(",%.2f"), G.GetValue()) : FString(TEXT(","))) + FString::Printf(TEXT(",%.2f"), A.Sole[Fi]);
				if (bPlantedCol) L += A.Planted ? (A.Planted(Fi) ? TEXT(",1") : TEXT(",0")) : TEXT(",");
			}
			Buffer += L + TEXT("\n");
			++Rows;
		}
		if (Buffer.Len() > 256 * 1024) Flush();
	}

	void End()
	{
		if (!bActive) return;
		Flush();
		bActive = false;
		if (Rows > 0) UE_LOG(LogTemp, Display, TEXT("POSELOG rows=%d actors=%d -> %s"), Rows, Actors.Num(), *Path);
	}

	bool IsActive() const { return bActive; }

private:
	void WriteHeader()
	{
		bPlantedCol = Actors.ContainsByPredicate([](const FActor& A) { return (bool)A.Planted; });
		for (const FActor& A : Actors)
		{
			for (const auto& F : A.Feet) { Labels.AddUnique(F.Key); FootLabels.Add(F.Key); }
			for (const auto& P : A.Points) Labels.AddUnique(P.Key);
		}
		FString H = TEXT("frame,t,actor,yaw,root_x,root_y,root_z");
		for (const FString& Label : Labels)
		{
			H += FString::Printf(TEXT(",%s_x,%s_y,%s_z"), *Label, *Label, *Label);
			if (FootLabels.Contains(Label))
			{
				H += FString::Printf(TEXT(",%s_gz,%s_sole"), *Label, *Label);
				if (bPlantedCol) H += FString::Printf(TEXT(",%s_planted"), *Label);
			}
		}
		Buffer += H + TEXT("\n");
		bHeader = true;
	}

	static TOptional<float> GroundZ(UWorld* W, const AActor* Owner, const FVector& P)
	{
		// The ground under the foot. A game with a height grid should log that instead (the same number the feet are fitted to).
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(PoseLogGround), false, Owner);
		if (W && W->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 30), P - FVector(0, 0, 400), ECC_Visibility, Q))
			return Hit.ImpactPoint.Z;
		return {};   // nothing under the foot (a jump over a gap): left empty, the check skips float and sink there
	}

	void Flush()
	{
		if (Buffer.IsEmpty()) return;
		FFileHelper::SaveStringToFile(Buffer, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(),
			FILEWRITE_Append);
		Buffer.Reset();
	}

	TArray<FActor> Actors;
	TArray<FString> Labels;
	TSet<FString> FootLabels;
	FString Path, Buffer;
	bool bActive = false, bHeader = false, bPlantedCol = false;
	int32 Rows = 0;
};

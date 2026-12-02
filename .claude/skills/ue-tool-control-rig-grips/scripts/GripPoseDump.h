// GripPoseDump.h -- REFERENCE: a hold recorded in the game itself, in the format poses_to_glb.py reads
// (then contact_check.py and render_hold.py). Copy it into the game's module.
//
// Saved/Poses/<name>.txt:
//   BONES <bone> <bone> ...                       every bone of the skeleton, in index order
//   REST  x y z qx qy qz qw  (per bone)           the reference pose in world space (cm; quaternion x y z w)
//   F <t> x y z qx qy qz qw  (held object, then per bone: world transform as drawn this frame)
// t is game seconds; poses_to_glb.py keys each sample at its own time (GLB time = t minus the first sample's t), at the
// dump's sample rate, so contact_check.py and render_hold.py take game seconds from the first sample.
//
// Dump the held object WHERE IT IS DRAWN (its component's world transform this frame), never the planned offset:
// a game that dumped the plan saw the handle across the knuckles in the check while the game drew it in the hand.
#pragma once

#include "CoreMinimal.h"
#include "AnimationRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/PlatformFileManager.h"
#include "Misc/Paths.h"

class FGripPoseDump
{
public:
	~FGripPoseDump() { End(); }

	bool Begin(const FString& Name, USkeletalMeshComponent* InSK)
	{
		SK = InSK;
		if (!SK || !SK->GetSkeletalMeshAsset()) return false;
		const FString Path = FPaths::ProjectSavedDir() / TEXT("Poses") / (Name + TEXT(".txt"));
		IPlatformFile& PF = FPlatformFileManager::Get().GetPlatformFile();
		PF.CreateDirectoryTree(*FPaths::GetPath(Path));
		File = PF.OpenWrite(*Path);
		if (!File) return false;
		const FReferenceSkeleton& Ref = SK->GetSkeletalMeshAsset()->GetRefSkeleton();
		FString Names = TEXT("BONES"), Rest = TEXT("REST");
		for (int32 i = 0; i < Ref.GetNum(); ++i)
		{
			Names += TEXT(" ") + Ref.GetBoneName(i).ToString();
			Rest += Line(FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, i) * SK->GetComponentTransform());
		}
		Write(Names);
		Write(Rest);
		return true;
	}

	void Frame(float GameSeconds, const FTransform& HeldObjectAsDrawn)
	{
		if (!File || !SK) return;
		FString L = FString::Printf(TEXT("F %.4f"), GameSeconds) + Line(HeldObjectAsDrawn);
		const int32 N = SK->GetSkeletalMeshAsset()->GetRefSkeleton().GetNum();
		for (int32 i = 0; i < N; ++i) L += Line(SK->GetBoneTransform(i));
		Write(L);
	}

	void End()
	{
		if (File) { File->Flush(); delete File; File = nullptr; }
	}

private:
	static FString Line(const FTransform& T)
	{
		const FVector P = T.GetLocation();
		const FQuat Q = T.GetRotation();
		return FString::Printf(TEXT(" %.3f %.3f %.3f %.6f %.6f %.6f %.6f"), P.X, P.Y, P.Z, Q.X, Q.Y, Q.Z, Q.W);
	}

	void Write(const FString& S)
	{
		const FString L = S + TEXT("\n");
		const FTCHARToUTF8 U(*L);
		File->Write(reinterpret_cast<const uint8*>(U.Get()), U.Length());
	}

	USkeletalMeshComponent* SK = nullptr;
	IFileHandle* File = nullptr;
};

// physasset_create.cpp -- build a physics asset for an imported character with small limbs kept (editor only).
// The editor's Python create_physics_asset uses the engine default minimum bone size of 20 cm and cannot change it: on scanned and
// stock rigs (Rocketbox, MakeHuman) it skips forearms and hands (hands then sit ~17 cm off the animation under Physics Control).
// This calls the same builder with a 6 cm minimum, drops jaw and thumb bodies, and logs every body so the limbs can be checked.
//   Build.cs, in an editor module or behind `if (Target.bBuildEditor)`: "UnrealEd", "PhysicsUtilities".
//   Compiles against UE 5.8 (editor target); the body counts it logs are the check.
//   Call from an editor utility, a commandlet, or a console command run with -ExecutePythonScript / -run=... before filming.
// FPhysicsAssetUtils::CreateFromSkeletalMesh and FPhysAssetCreateParams are in Developer/PhysicsUtilities/Public/PhysicsAssetUtils.h.
#if WITH_EDITOR
#include "PhysicsAssetUtils.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Engine/SkeletalMesh.h"
#include "UObject/SavePackage.h"

UPhysicsAsset* CreateCharacterPhysicsAsset(USkeletalMesh* Mesh, const FString& PackagePath /* e.g. /Game/Chars/Hero_PA */,
	float MinBoneSizeCm = 6.f)
{
	if (!Mesh) return nullptr;
	UPackage* Pkg = CreatePackage(*PackagePath);
	UPhysicsAsset* PA = NewObject<UPhysicsAsset>(Pkg, *FPackageName::GetShortName(PackagePath), RF_Public | RF_Standalone);

	FPhysAssetCreateParams P;                 // defaults: capsules (EFG_Sphyl), dominant weight, constraints on
	P.MinBoneSize = MinBoneSizeCm;            // the engine default is 20
	FText Err;
	if (!FPhysicsAssetUtils::CreateFromSkeletalMesh(PA, Mesh, P, Err, /*bSetToMesh=*/true, /*bShowProgress=*/false))
	{
		UE_LOG(LogTemp, Warning, TEXT("PHYSASSET_FAIL %s: %s"), *Mesh->GetName(), *Err.ToString());
		return nullptr;
	}
	// jaw and thumb bodies jitter against their neighbours and add nothing to a hit reaction
	for (int32 i = PA->SkeletalBodySetups.Num() - 1; i >= 0; --i)
	{
		const FString B = PA->SkeletalBodySetups[i] ? PA->SkeletalBodySetups[i]->BoneName.ToString().ToLower() : FString();
		if (B.Contains(TEXT("jaw")) || B.Contains(TEXT("thumb")) || B.Contains(TEXT("finger0"))) FPhysicsAssetUtils::DestroyBody(PA, i);
	}
	FString Names;
	for (const USkeletalBodySetup* BS : PA->SkeletalBodySetups) if (BS) Names += BS->BoneName.ToString() + TEXT(" ");
	UE_LOG(LogTemp, Display, TEXT("PHYSASSET %s bodies=%d constraints=%d min_bone_cm=%.0f: %s"), *Mesh->GetName(),
		PA->SkeletalBodySetups.Num(), PA->ConstraintSetup.Num(), MinBoneSizeCm, *Names);
	PA->MarkPackageDirty();
	FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
	UPackage::SavePackage(Pkg, PA, *FPackageName::LongPackageNameToFilename(PackagePath, FPackageName::GetAssetPackageExtension()), Args);
	Mesh->MarkPackageDirty();                 // bSetToMesh assigned it: save the mesh too
	return PA;
}
#endif

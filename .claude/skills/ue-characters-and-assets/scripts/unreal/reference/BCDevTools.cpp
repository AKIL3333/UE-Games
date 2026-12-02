#include "BCDevTools.h"
#include "PhysicsEngine/BodySetup.h"
#include "Engine/Texture.h"
#include "EditorFramework/AssetImportData.h"
#include "MaterialShared.h"
#include "RHIShaderPlatform.h"
#include "Engine/Brush.h"
#include "Engine/Polys.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Model.h"

bool UBCDevTools::ResetTextureImportRecord(UTexture* Texture, const FString& SourcePath)
{
#if WITH_EDITORONLY_DATA
	if (!Texture) return false;
	Texture->Modify();
	UAssetImportData* Fresh = NewObject<UAssetImportData>(Texture);
	if (!SourcePath.IsEmpty()) Fresh->UpdateFilenameOnly(SourcePath);
	Texture->AssetImportData = Fresh; Texture->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

FString UBCDevTools::MaterialErrors(UMaterial* Material)
{
	if (!Material) return TEXT("no material");
	FMaterialResource* R = Material->GetMaterialResource(GMaxRHIShaderPlatform);
	if (!R) return TEXT("no resource");
	R->FinishCompilation();
	return FString::Join(R->GetCompileErrors(), TEXT(" | "));
}

bool UBCDevTools::EnsureCollectionScalar(UMaterialParameterCollection* Collection, FName Name, float DefaultValue)
{
#if WITH_EDITOR
	if (!Collection) return false;
	for (FCollectionScalarParameter& P : Collection->ScalarParameters) if (P.ParameterName == Name) { P.DefaultValue = DefaultValue; return true; }
	Collection->Modify();
	FCollectionScalarParameter P; P.ParameterName = Name; P.DefaultValue = DefaultValue; P.Id = FGuid::NewGuid(); Collection->ScalarParameters.Add(P);
	Collection->PostEditChange(); Collection->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

bool UBCDevTools::EnsureCollectionVector(UMaterialParameterCollection* Collection, FName Name, FLinearColor DefaultValue)
{
#if WITH_EDITOR
	if (!Collection) return false;
	for (FCollectionVectorParameter& P : Collection->VectorParameters) if (P.ParameterName == Name) { P.DefaultValue = DefaultValue; return true; }
	Collection->Modify();
	FCollectionVectorParameter P; P.ParameterName = Name; P.DefaultValue = DefaultValue; P.Id = FGuid::NewGuid(); Collection->VectorParameters.Add(P);
	Collection->PostEditChange(); Collection->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

bool UBCDevTools::UseComplexCollision(UStaticMesh* Mesh)
{
#if WITH_EDITOR
	if (!Mesh) return false;
	Mesh->CreateBodySetup(); UBodySetup* B = Mesh->GetBodySetup(); if (!B) return false;
	B->Modify(); B->CollisionTraceFlag = CTF_UseComplexAsSimple; B->InvalidatePhysicsData(); B->CreatePhysicsMeshes(); Mesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

bool UBCDevTools::SetTranslucencyFlags(UMaterial* Material, bool bOutputVelocity, bool bResponsiveAA)
{
#if WITH_EDITOR
	if (!Material) return false;
	Material->Modify(); Material->bOutputTranslucentVelocity = bOutputVelocity; Material->bEnableResponsiveAA = bResponsiveAA; Material->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

int32 UBCDevTools::ClearBrushEngineMaterials(UWorld* World)
{
	if (!World || !World->PersistentLevel) return -1;
	int32 N = 0;
	auto IsEngine = [](const UMaterialInterface* M) { return M && M->GetPathName().StartsWith(TEXT("/Engine/")); };
	auto ClearModel = [&](UModel* Model)
	{
		if (!Model) return;
		if (Model->Polys)
			for (FPoly& P : Model->Polys->Element)
				if (IsEngine(P.Material)) { Model->Polys->Modify(); P.Material = nullptr; ++N; }
		for (FBspSurf& S : Model->Surfs)
			if (IsEngine(S.Material)) { Model->Modify(); S.Material = nullptr; ++N; }
	};
	ClearModel(World->PersistentLevel->Model);
	for (TActorIterator<ABrush> It(World); It; ++It) ClearModel(It->Brush);
	if (N) World->PersistentLevel->MarkPackageDirty();
	return N;
}

#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Materials/Material.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialParameterCollection.h"
#include "Engine/StaticMesh.h"
#include "BCDevTools.generated.h"

/** Build-time helpers called from the Python asset scripts in Tools/unreal. Nothing here runs in the game. */
UCLASS()
class MYGAME_API UBCDevTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** Replaces a texture's re-import record (which stores the absolute path it came from) with a plain one holding SourcePath. */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static bool ResetTextureImportRecord(UTexture* Texture, const FString& SourcePath);
	/** Compiles a material for the running platform and returns its compile errors (empty when it compiles). Needs a real renderer. */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static FString MaterialErrors(UMaterial* Material);
	/** Adds (or updates) a scalar parameter on a material parameter collection (not reachable from Python). */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static bool EnsureCollectionScalar(UMaterialParameterCollection* Collection, FName Name, float DefaultValue);
	/** Adds (or updates) a vector parameter on a material parameter collection. */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static bool EnsureCollectionVector(UMaterialParameterCollection* Collection, FName Name, FLinearColor DefaultValue);
	/** Uses the visible mesh for queries (the camera, the tug's hull traces): complex-as-simple collision. */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static bool UseComplexCollision(UStaticMesh* Mesh);
	/** Sets a material's translucency sort/lighting flags that Python cannot reach reliably; returns false if the material is null. */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static bool SetTranslucencyFlags(UMaterial* Material, bool bOutputVelocity, bool bResponsiveAA);
	/** Clears every engine material held by the level's brushes (the default builder brush's polygons and the BSP surfaces) and
	    returns how many it cleared (from an earlier game: a new level's brush holds /Engine/EngineMaterials/WorldGridMaterial). */
	UFUNCTION(BlueprintCallable, Category = "BU|Dev") static int32 ClearBrushEngineMaterials(UWorld* World);
};

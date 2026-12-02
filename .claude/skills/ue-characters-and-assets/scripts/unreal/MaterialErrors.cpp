// Reference: the editor helper check_materials.py calls. Python cannot read a material's compile errors, so the game's own
// Blueprint function library exposes them. Add it to the library (here UXXDevTools; Python sees it as unreal.XXDevTools and
// the function as material_errors), and wrap it in WITH_EDITOR guards if the library also builds for Shipping.
//
// Header (Public/XXDevTools.h):
//
//   #pragma once
//   #include "Kismet/BlueprintFunctionLibrary.h"
//   #include "XXDevTools.generated.h"
//   UCLASS()
//   class UXXDevTools : public UBlueprintFunctionLibrary
//   {
//       GENERATED_BODY()
//   public:
//       /** Compile errors of a material for the running RHI's shader platform ("" when it compiles; "no resource" without a renderer). */
//       UFUNCTION(BlueprintCallable, Category = "XX|Dev")
//       static FString MaterialErrors(UMaterial* Material);
//   };
//
// Source (Private/XXDevTools.cpp):

#include "XXDevTools.h"
#include "Materials/Material.h"
#include "MaterialShared.h"

FString UXXDevTools::MaterialErrors(UMaterial* Material)
{
	if (!Material) return TEXT("no material");
	FMaterialResource* R = Material->GetMaterialResource(GMaxRHIShaderPlatform);
	if (!R) return TEXT("no resource");
	R->FinishCompilation();
	return FString::Join(R->GetCompileErrors(), TEXT(" | "));
}

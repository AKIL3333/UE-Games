#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FCWorld.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class UDirectionalLightComponent;
class USkyLightComponent;
class UExponentialHeightFogComponent;
class UPostProcessComponent;
class UPCGComponent;
class UMaterialInterface;

DECLARE_LOG_CATEGORY_EXTERN(LogFC, Log, All);

/** Builds the whole environment at BeginPlay from FCPlanData.h: terrain and ice, sky and light, the rope bridge
 *  (spline meshes), the igloo camp (PCG graph with the FC igloo grammar node), props and seeded Poisson scatter. */
UCLASS()
class MYGAME_API AFCWorld : public AActor
{
	GENERATED_BODY()

public:
	AFCWorld();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	static float RavineCentre(float Xm);
	static float HeightAt(float Xm, float Ym);

private:
	void BuildSkyAndLight();
	void BuildTerrain();
	void BuildRavineRocks();
	void BuildBridge();
	void BuildIgloos();
	void BuildCamp();
	void BuildScatter();

	bool GroundAt(float Xm, float Ym, FVector& OutPos, FVector& OutNormal) const;
	UStaticMesh* Mesh(const FString& Name) const;
	TArray<UStaticMesh*> Variants(const FString& Id) const;
	UInstancedStaticMeshComponent* Ism(UStaticMesh* M, bool bShadows = true);
	UStaticMeshComponent* Place(UStaticMesh* M, const FTransform& Xf, bool bShadows = true);
	UPointLightComponent* AddPointLight(const FVector& Pos, const FLinearColor& Col, float Lumens, float Radius, bool bFlicker, bool bShadows);
	void AddRope(const TArray<FVector>& Points, float Thickness, UMaterialInterface* Override = nullptr);
	void BuildLianas(const TArray<FVector>& TreeTops);
	bool InKeepout(float Xm, float Ym, float Extra) const;
	float CameraPathDistance(float Xm, float Ym) const;

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Terrain;
	UPROPERTY() TObjectPtr<UPCGComponent> Pcg;
	UPROPERTY() TMap<TObjectPtr<UStaticMesh>, TObjectPtr<UInstancedStaticMeshComponent>> Isms;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Flicker;
	TArray<float> FlickerBase;
	TArray<FVector2D> Occupied;   // placed footprints (x, y in m) with radius in a parallel array
	TArray<float> OccupiedR;
	TArray<FVector> TreeTops;   // near-tree canopy anchor points (cm) for lianas
	int32 Problems = 0;
};

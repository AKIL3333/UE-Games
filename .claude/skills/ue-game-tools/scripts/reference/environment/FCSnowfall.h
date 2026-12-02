#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FCSnowfall.generated.h"

class UInstancedStaticMeshComponent;

/** Snowfall as one instanced mesh of flakes in a box that follows the camera; each flake's position is a pure function
 *  of world time (seeded), so any render of the film gives the same snow. */
UCLASS()
class MYGAME_API AFCSnowfall : public AActor
{
	GENERATED_BODY()

public:
	AFCSnowfall();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Flakes;
	TArray<FVector> Base;
	TArray<FVector> Vel;
	TArray<float> Phase;
	TArray<float> Size;
	TArray<FTransform> Scratch;
};

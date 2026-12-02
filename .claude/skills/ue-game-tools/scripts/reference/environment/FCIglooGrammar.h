#pragma once

#include "CoreMinimal.h"
#include "PCGElement.h"
#include "PCGSettings.h"
#include "FCIglooGrammar.generated.h"

/**
 * PCG "Grammar" stage for the igloo camp (ue5-pcg-building): igloo centre points in, snow-block points out.
 * Each input point: location = floor centre, yaw = entrance direction, Scale.X = inner radius (m).
 * Rules: footprint -> courses (dome profile, block count per course from circumference) -> blocks (staggered,
 * leaning inward) -> door gap -> entrance tunnel -> cap. Settings also describe one wind-wall arc.
 * Every output block carries a seed derived from (igloo, course, index), so the mesh selector is deterministic.
 */
UCLASS(BlueprintType, ClassGroup = (Procedural))
class MYGAME_API UFCIglooGrammarSettings : public UPCGSettings
{
	GENERATED_BODY()

public:
#if WITH_EDITOR
	virtual FName GetDefaultNodeName() const override { return FName(TEXT("FCIglooGrammar")); }
	virtual FText GetDefaultNodeTitle() const override { return NSLOCTEXT("FCIglooGrammar", "Title", "FC Igloo Grammar"); }
	virtual EPCGSettingsType GetType() const override { return EPCGSettingsType::Spatial; }
#endif

	UPROPERTY(EditAnywhere, Category = Settings) float BlockLength = 60.f;   // cm along the course (mesh X)
	UPROPERTY(EditAnywhere, Category = Settings) float BlockDepth = 34.f;    // cm radial (mesh Y)
	UPROPERTY(EditAnywhere, Category = Settings) float BlockHeight = 30.f;   // cm (mesh Z)
	UPROPERTY(EditAnywhere, Category = Settings) float DomeAspect = 1.18f;   // dome height / radius
	UPROPERTY(EditAnywhere, Category = Settings) float DoorHalfAngleDeg = 21.f;
	UPROPERTY(EditAnywhere, Category = Settings) int32 DoorCourses = 4;
	UPROPERTY(EditAnywhere, Category = Settings) float TunnelLength = 150.f; // cm
	UPROPERTY(EditAnywhere, Category = Settings) float TunnelHalfWidth = 52.f;
	UPROPERTY(EditAnywhere, Category = Settings) FVector WallCentre = FVector::ZeroVector;   // cm, z = ground
	UPROPERTY(EditAnywhere, Category = Settings) float WallRadius = 0.f;    // cm; 0 = no wall
	UPROPERTY(EditAnywhere, Category = Settings) float WallFromDeg = 0.f;
	UPROPERTY(EditAnywhere, Category = Settings) float WallToDeg = 0.f;
	UPROPERTY(EditAnywhere, Category = Settings) int32 WallCourses = 3;
	UPROPERTY(EditAnywhere, Category = Settings) TArray<float> WallGround;  // ground z (cm) sampled along the arc, 0..1

protected:
	virtual TArray<FPCGPinProperties> InputPinProperties() const override { return Super::DefaultPointInputPinProperties(); }
	virtual TArray<FPCGPinProperties> OutputPinProperties() const override { return Super::DefaultPointOutputPinProperties(); }
	virtual FPCGElementPtr CreateElement() const override;
};

class FFCIglooGrammarElement : public IPCGElement
{
protected:
	virtual bool ExecuteInternal(FPCGContext* Context) const override;
	virtual bool IsCacheable(const UPCGSettings* InSettings) const override { return true; }
	virtual bool CanExecuteOnlyOnMainThread(FPCGContext* Context) const override { return false; }
	virtual bool SupportsBasePointDataInputs(FPCGContext* InContext) const override { return true; }
};

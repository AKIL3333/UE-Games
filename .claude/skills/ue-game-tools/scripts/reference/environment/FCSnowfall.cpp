#include "FCSnowfall.h"

#include "FCPlanData.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"

AFCSnowfall::AFCSnowfall()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // after the camera has moved this frame
	Flakes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Flakes"));
	RootComponent = Flakes;
	Flakes->SetMobility(EComponentMobility::Movable);
	Flakes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Flakes->SetCastShadow(false);
	Flakes->bAffectDynamicIndirectLighting = false;
	Flakes->bAffectDistanceFieldLighting = false;
}

void AFCSnowfall::BeginPlay()
{
	Super::BeginPlay();
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/FC/Meshes/SM_Flake.SM_Flake"));
	if (!Mesh)
	{
		UE_LOG(LogTemp, Warning, TEXT("FC_PROBLEM snowfall: SM_Flake missing"));
		return;
	}
	Flakes->SetStaticMesh(Mesh);
	const int32 N = static_cast<int32>(FCPlan::Snow[0]);
	const FVector Box(FCPlan::Snow[1] * 100.f, FCPlan::Snow[2] * 100.f, FCPlan::Snow[3] * 100.f);
	FRandomStream Rng(FCPlan::Seed * 31 + 5);
	Base.SetNum(N); Vel.SetNum(N); Phase.SetNum(N); Size.SetNum(N); Scratch.SetNum(N);
	for (int32 I = 0; I < N; ++I)
	{
		Base[I] = FVector(Rng.FRandRange(0, Box.X), Rng.FRandRange(0, Box.Y), Rng.FRandRange(0, Box.Z));
		const float Fall = FCPlan::Snow[4] * 100.f * Rng.FRandRange(0.6f, 1.35f);
		Vel[I] = FVector(FCPlan::Snow[5] * 100.f * Rng.FRandRange(0.6f, 1.4f), FCPlan::Snow[6] * 100.f * Rng.FRandRange(0.4f, 1.6f), -Fall);
		Phase[I] = Rng.FRandRange(0.f, 2.f * UE_PI);
		Size[I] = Rng.FRandRange(1.6f, 3.4f);
		Scratch[I] = FTransform(FQuat::Identity, Base[I], FVector(Size[I]));
	}
	Flakes->AddInstances(Scratch, false, true, false);
}

void AFCSnowfall::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Base.Num() == 0) { return; }
	APlayerCameraManager* Pcm = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector Cam = Pcm ? Pcm->GetCameraLocation() : FVector::ZeroVector;
	const FVector Box(FCPlan::Snow[1] * 100.f, FCPlan::Snow[2] * 100.f, FCPlan::Snow[3] * 100.f);
	const FVector Corner = Cam - Box * 0.5f;
	const float T = GetWorld()->GetTimeSeconds();
	for (int32 I = 0; I < Base.Num(); ++I)
	{
		const float Sway = 18.f * FMath::Sin(T * 0.9f + Phase[I]);
		FVector P = Base[I] + Vel[I] * T + FVector(Sway, 0.6f * Sway, 0.f) - Corner;
		P.X = FMath::Fmod(P.X, Box.X); if (P.X < 0) { P.X += Box.X; }
		P.Y = FMath::Fmod(P.Y, Box.Y); if (P.Y < 0) { P.Y += Box.Y; }
		P.Z = FMath::Fmod(P.Z, Box.Z); if (P.Z < 0) { P.Z += Box.Z; }
		const FVector W = Corner + P;
		const float Near = FMath::Clamp((FVector::Dist(W, Cam) - 120.f) / 80.f, 0.f, 1.f);   // shrink to nothing near the lens
		Scratch[I] = FTransform(FQuat::Identity, W, FVector(Size[I] * Near));
	}
	Flakes->BatchUpdateInstancesTransforms(0, Scratch, /*bWorldSpace=*/true, /*bMarkRenderStateDirty=*/true, /*bTeleport=*/false);
}

#include "__NAME__GameMode.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

A__NAME__GameMode::A__NAME__GameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // after the camera is final for this frame
}

void A__NAME__GameMode::BeginPlay()
{
	Super::BeginPlay();
	BuildStarterScene();

	const TCHAR* Cmd = FCommandLine::Get();
	FParse::Value(Cmd, TEXT("-quitat="), QuitAt);
	int32 Clip = 0;
	if (FParse::Value(Cmd, TEXT("-clip="), Clip) && Clip > 0)
	{
		const FString Prefix = FPaths::ProjectSavedDir() / TEXT("clips") / FString::Printf(TEXT("clip%d"), Clip);
		const FString Frames = FParse::Param(Cmd, TEXT("filmframes")) ? Prefix + TEXT("_frames") : FString();
		Film.SetShowUI(!FParse::Param(Cmd, TEXT("filmnoui")));
		if (Film.Begin(FPaths::ConvertRelativePathToFull(Prefix), Frames.IsEmpty() ? Frames : FPaths::ConvertRelativePathToFull(Frames)))
		{
			Film.Cut(TEXT("chase"));      // the play camera from the first frame
			Pose.Begin(FPaths::ConvertRelativePathToFull(Prefix));
		}
	}
	UE_LOG(LogTemp, Display, TEXT("GAME start quitat=%.1f film=%d"), QuitAt, Film.IsActive() ? 1 : 0);
}

void A__NAME__GameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Elapsed += DeltaSeconds;
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (bQuitting)
	{
		// one tick after the last filmed frame, so that frame has been drawn and captured before the recorder closes
		if (Film.IsActive()) Film.End();
		Pose.End();
		UE_LOG(LogTemp, Display, TEXT("GAME quit at %.2f s"), Elapsed);
		UKismetSystemLibrary::QuitGame(this, PC, EQuitPreference::Quit, false);
		SetActorTickEnabled(false);
		return;
	}
	if (QuitAt > 0.f && Elapsed >= QuitAt)
	{
		bQuitting = true;    // no frame is requested on this tick
		return;
	}
	if (Film.IsActive() && PC && PC->PlayerCameraManager)
	{
		// The subject's box goes here once the game has one: FFilmRecorder::SubjectScreenBox(PC, Subject)
		Pose.Frame(Film.FrameIndex(), Elapsed);   // before Film.Frame(), so both logs give this frame the same index
		Film.Frame(PC->PlayerCameraManager->GetCameraCacheView(), FBox2D(ForceInit), 0.f, 1.f);
	}
}

void A__NAME__GameMode::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Film.IsActive()) Film.End();
	Pose.End();
	Super::EndPlay(Reason);
}

void A__NAME__GameMode::BuildStarterScene()
{
	// A sun and a sky from engine classes (no engine assets), so the first film shows something. Replace with the game.
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ADirectionalLight* Sun = GetWorld()->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-12.f, 40.f, 0.f), P))
	{
		UDirectionalLightComponent* L = Cast<UDirectionalLightComponent>(Sun->GetLightComponent());
		Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
		if (L) { L->SetIntensity(6.f); L->SetAtmosphereSunLight(true); }
	}
	GetWorld()->SpawnActor<ASkyAtmosphere>(FVector::ZeroVector, FRotator::ZeroRotator, P);
}

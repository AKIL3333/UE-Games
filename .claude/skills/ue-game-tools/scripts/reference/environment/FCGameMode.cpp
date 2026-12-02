#include "FCGameMode.h"

#include "FCSnowfall.h"
#include "FCWorld.h"
#include "Engine/Engine.h"
#include "LevelSequence.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "MoviePipelineAntiAliasingSetting.h"
#include "MoviePipelineDeferredPasses.h"
#include "MoviePipelineGameOverrideSetting.h"
#include "MoviePipelineImageSequenceOutput.h"
#include "MoviePipelineOutputSetting.h"
#include "MoviePipelinePrimaryConfig.h"
#include "MoviePipelineQueue.h"
#include "MoviePipelineQueueEngineSubsystem.h"
#include "TimerManager.h"

AFCGameMode::AFCGameMode()
{
	DefaultPawnClass = nullptr;
	HUDClass = nullptr;
}

void AFCGameMode::StartPlay()
{
	Super::StartPlay();
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	GetWorld()->SpawnActor<AFCWorld>(AFCWorld::StaticClass(), FTransform::Identity, P);
	GetWorld()->SpawnActor<AFCSnowfall>(AFCSnowfall::StaticClass(), FTransform::Identity, P);
	if (FParse::Value(FCommandLine::Get(), TEXT("-fcrender="), RenderDir))
	{
		// give the PCG graph and texture streaming a moment before the render job takes the world clock
		GetWorldTimerManager().SetTimer(RenderTimer, this, &AFCGameMode::StartRender, 3.0f, false);
	}
}

void AFCGameMode::StartRender()
{
	FString SeqName = TEXT("LS_Fly");
	FParse::Value(FCommandLine::Get(), TEXT("-fcseq="), SeqName);
	ULevelSequence* Seq = LoadObject<ULevelSequence>(nullptr, *FString::Printf(TEXT("/Game/FC/Cine/%s.%s"), *SeqName, *SeqName));
	UMoviePipelineQueueEngineSubsystem* Sub = GEngine->GetEngineSubsystem<UMoviePipelineQueueEngineSubsystem>();
	if (!Seq || !Sub)
	{
		UE_LOG(LogFC, Error, TEXT("FC_PROBLEM render: sequence=%d subsystem=%d"), Seq != nullptr, Sub != nullptr);
		FGenericPlatformMisc::RequestExit(false);
		return;
	}
	UMoviePipelineExecutorJob* Job = Sub->AllocateJob(Seq);
	UMoviePipelinePrimaryConfig* Cfg = Job->GetConfiguration();

	int32 Step = 1, TSamples = 1, Pct = 100;
	FParse::Value(FCommandLine::Get(), TEXT("-fcstep="), Step);
	FParse::Value(FCommandLine::Get(), TEXT("-fctsamples="), TSamples);
	FParse::Value(FCommandLine::Get(), TEXT("-fcpct="), Pct);
	FString Range;
	FParse::Value(FCommandLine::Get(), TEXT("-fcrange="), Range);

	UMoviePipelineOutputSetting* Out = Cast<UMoviePipelineOutputSetting>(Cfg->FindOrAddSettingByClass(UMoviePipelineOutputSetting::StaticClass()));
	Out->OutputDirectory.Path = RenderDir;
	Out->FileNameFormat = TEXT("f{frame_number}");
	Out->OutputResolution = FIntPoint(1920 * Pct / 100, 1080 * Pct / 100);
	Out->bOverrideExistingOutput = true;
	Out->ZeroPadFrameNumbers = 4;
	Out->OutputFrameStep = FMath::Max(1, Step);
	FString A, B;
	if (Range.Split(TEXT("-"), &A, &B))
	{
		Out->bUseCustomPlaybackRange = true;
		Out->CustomStartFrame = FCString::Atoi(*A);
		Out->CustomEndFrame = FCString::Atoi(*B);
	}

	UMoviePipelineAntiAliasingSetting* Aa = Cast<UMoviePipelineAntiAliasingSetting>(Cfg->FindOrAddSettingByClass(UMoviePipelineAntiAliasingSetting::StaticClass()));
	Aa->SpatialSampleCount = 1;
	Aa->TemporalSampleCount = FMath::Max(1, TSamples);
	Aa->bOverrideAntiAliasing = true;
	Aa->AntiAliasingMethod = EAntiAliasingMethod::AAM_TSR;
	Aa->EngineWarmUpCount = 90;
	Aa->RenderWarmUpCount = 48;
	Aa->bRenderWarmUpFrames = true;
	Aa->bUseCameraCutForWarmUp = false;

	UMoviePipelineGameOverrideSetting* Game = Cast<UMoviePipelineGameOverrideSetting>(Cfg->FindOrAddSettingByClass(UMoviePipelineGameOverrideSetting::StaticClass()));
	Game->bCinematicQualitySettings = true;
	Game->TextureStreaming = EMoviePipelineTextureStreamingMethod::FullyLoad;
	Game->bUseHighQualityShadows = true;
	Game->bDisableGPUTimeout = true;

	Cfg->FindOrAddSettingByClass(UMoviePipelineDeferredPassBase::StaticClass());
	Cfg->FindOrAddSettingByClass(UMoviePipelineImageSequenceOutput_PNG::StaticClass());

	if (Step > 1)
	{
		// test stills jump the clock between frames: motion vectors would smear the whole image
		GEngine->Exec(GetWorld(), TEXT("r.MotionBlurQuality 0"));
	}
	Sub->OnRenderFinished.AddDynamic(this, &AFCGameMode::OnRenderDone);
	UE_LOG(LogFC, Log, TEXT("FC_EVENT render start dir=%s step=%d tsamples=%d pct=%d range=%s"), *RenderDir, Step, TSamples, Pct, *Range);
	Sub->RenderJob(Job);
}

void AFCGameMode::OnRenderDone(FMoviePipelineOutputData Results)
{
	UE_LOG(LogFC, Log, TEXT("FC_EVENT render finished success=%d"), Results.bSuccess ? 1 : 0);
	FGenericPlatformMisc::RequestExit(false);
}

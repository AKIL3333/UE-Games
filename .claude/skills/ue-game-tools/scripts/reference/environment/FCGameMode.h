#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MoviePipelineBase.h"
#include "FCGameMode.generated.h"

/** Spawns the world and the snowfall. With -fcrender=<dir> it renders /Game/FC/Cine/LS_Fly through the Movie Render
 *  Queue runtime API (1920x1080 PNG frames) and quits when done. Options: -fcstep=N (every Nth frame), -fcrange=A-B,
 *  -fctsamples=N (temporal samples), -fcpct=N (resolution %). */
UCLASS()
class MYGAME_API AFCGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AFCGameMode();
	virtual void StartPlay() override;

private:
	void StartRender();
	UFUNCTION() void OnRenderDone(FMoviePipelineOutputData Results);
	FString RenderDir;
	FTimerHandle RenderTimer;
};

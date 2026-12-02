// The starting game mode: a starter scene lit from code, and filming on request.
//   -clip=<N>      write Saved/clips/clip<N>_director.csv and _track.csv (FilmRecorder)
//   -filmframes    also every frame as a PNG in Saved/clips/clip<N>_frames/ (film_clip.sh encodes them), UI included
//   -filmnoui      film without the UMG/Slate layer (a clean plate; a canvas HUD is always in)
//   -quitat=<s>    quit after <s> seconds of game time (every scripted run needs its own end)
// Replace the starter scene with the game; keep the filming hooks: Event() and Cut() where the game raises them,
// and the subject's screen box in Frame() once the game has a subject.
// Every character or animal that moves on camera: Pose.Add(...) once it exists (PoseLog.h shows how); the clip then
// also gets clip<N>_pose.csv, and run_all.sh adds the motion check. With nothing added, no pose log is written.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "FilmRecorder.h"
#include "PoseLog.h"
#include "__NAME__GameMode.generated.h"

UCLASS()
class A__NAME__GameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	A__NAME__GameMode();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void BuildStarterScene();

	FFilmRecorder Film;
	FPoseLog Pose;
	double Elapsed = 0.0;
	float QuitAt = 0.f;
	bool bQuitting = false;
};

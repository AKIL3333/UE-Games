// FilmRecorder.h -- REFERENCE: one filmed clip written the way ue-visual-quality's checks read it
// (scripts/checks/README.md, "Input format"). Copy it into the game's module and adapt the names.
//
// It writes, for a clip prefix such as <Project>/Saved/clips/clip1:
//   clip1_director.csv   kind,frame,name   (event rows and cut rows)
//   clip1_track.csv      one row per frame: subject screen box, camera position, rotation, FOV, focus, exposure
//   clip1_meta.json      whatever the game passes to SetMetaJson (the sun, a calibration pole)
// and, when a frames folder is given, every frame as f_000000.png ... plus frames.csv (one row per frame requested),
// compressed on worker threads with at most 64 frames in flight.
//
// Run the game with -UseFixedTimeStep -FPS=60 -RenderOffscreen -nosound so game time moves exactly 1/60 s a frame however
// slowly the GPU draws; then: ffmpeg -framerate 60 -start_number 0 -i <frames>/f_%06d.png -c:v libx264 -crf 16
// -pix_fmt yuv420p <prefix>.mp4. Without a frames folder it writes the logs only, for a screen recording made
// frame-exact with ue-tool-frame-exact-filming.
//
// Each tick, after the camera is final: Event()/Cut() for anything that happened this frame, then Frame().
// Build.cs: "ImageWrapper" (and "Engine", "Core").
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraTypes.h"

class APlayerController;
class AActor;
class IFileHandle;

class FFilmRecorder
{
public:
	~FFilmRecorder();

	// Prefix: <Project>/Saved/clips/clip<N>. FramesDir: empty for logs only.
	bool Begin(const FString& InPrefix, const FString& InFramesDir);
	// A game event on the current frame (a goal, a jump, a hit): the reason a cut may follow.
	void Event(const FString& Name);
	// The first frame of a shot. "chase" returns to the live play camera. Log it in the SAME tick that moves the camera to
	// the new shot, before Frame(): a cut logged a tick early or late leaves a one-frame camera snap that cam_jumps fails.
	void Cut(const FString& ShotId);
	// Once per rendered frame. SubjectBox: invalid (bIsValid false) when the subject is off screen.
	void Frame(const FMinimalViewInfo& View, const FBox2D& SubjectBox, float FocusDistCm, float Exposure);
	// Written at End(), e.g. {"sun": {"az": 210, "el": 9}}.
	void SetMetaJson(const FString& Json) { MetaJson = Json; }
	// The frames include the UI layer (UMG/Slate widgets: HUD, title and result cards, captions), as the player sees
	// them; false leaves that layer out (a clean plate). A canvas HUD (AHUD::DrawHUD) draws into the scene and is in the
	// frames either way. The checks assume the UI is there: "HUD gone before the ending", menus, captions.
	void SetShowUI(bool bShow) { bShowUI = bShow; }
	// Waits for every frame to reach the disk, closes the logs. Logs FILM written=N failed=M frames=K. Call it on the tick
	// AFTER the last Frame(): that frame is captured only when it draws, so End() in the same tick loses it (uncaptured=1).
	bool End(float TimeoutSeconds = 120.f);

	int32 FrameIndex() const { return Index; }
	bool IsActive() const { return bActive; }

	// The subject's screen box: the 8 corners of its bounds projected through the player's view.
	static FBox2D SubjectScreenBox(APlayerController* PC, const AActor* Subject);

private:
	void OnCaptured(int32 Width, int32 Height, const TArray<FColor>& Pixels);
	void WriteLine(IFileHandle* File, const FString& Line);

	FString Prefix, FramesDir, MetaJson;
	IFileHandle* Director = nullptr;
	IFileHandle* Track = nullptr;
	IFileHandle* FramesCsv = nullptr;
	FDelegateHandle CaptureHandle;
	TArray<FString> Pending;                  // file names waiting for their capture, in request order
	TSharedPtr<TAtomic<int32>, ESPMode::ThreadSafe> InFlight, Written, Failed;
	int32 Index = 0;
	bool bActive = false;
	bool bShowUI = true;
};

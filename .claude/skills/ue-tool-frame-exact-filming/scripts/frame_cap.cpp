// frame_cap.cpp -- the game side of frame-exact filming (references/setup.md). Paste into your game mode and HUD.
// Run the game with  -cap=14 -UseFixedTimeStep -FPS=60 , record the screen at 1920x1080 60 fps, then
//   python3 exact.py <recording> <out.mp4> [--audio <real-time take>]
//   UE 5.8: AGameModeBase does not tick by default: set PrimaryActorTick.bCanEverTick = true in the game mode's
//   constructor (AGameMode does it already).
//   Build.cs: "RenderCore", "RHI".   The HUD class must be the game mode's HUDClass.  Cap and FrameIdx are public members:
//     int32 Cap = 0, FrameIdx = 0;
//   Includes in the game mode .cpp: "RenderingThread.h", "RHICommandList.h", "HAL/PlatformProcess.h", "Misc/Parse.h",
//   "Misc/CommandLine.h".  In the HUD .cpp: "Engine/Canvas.h", "Engine/World.h".

// ---- game mode: read the switch once
void AMyGameMode::StartPlay()
{
	Super::StartPlay();
	FParse::Value(FCommandLine::Get(), TEXT("cap="), Cap);
}

// ---- game mode Tick: first thing, EVERY frame. Wait for the GPU to finish, then a fixed real-time pause, so the recorder sees
//      every frame once. (A sleep without the GPU wait still skips frames on a busy GPU; a conditional sleep lets the frame
//      after a hitch flash by unseen.)
void AMyGameMode::Tick(float Dt)
{
	Super::Tick(Dt);
	++FrameIdx;
	if (Cap > 0)
	{
		FlushRenderingCommands();
		ENQUEUE_RENDER_COMMAND(FrameCapWait)([](FRHICommandListImmediate& RHICmdList) { RHICmdList.BlockUntilGPUIdle(); });
		FlushRenderingCommands();
		FPlatformProcess::Sleep(1.f / float(Cap));
	}
	// ... the game's own tick. If your recorder decides the game is "up" from log lines, log a heartbeat every ~30 frames
	//     while the title shows, or recording starts late and the title is missed.
}

// ---- HUD: the corner marker, an 8 px square bottom-left cycling three greys by frame number; drawn last, over everything
void AMyHUD::DrawHUD()
{
	Super::DrawHUD();
	const AMyGameMode* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AMyGameMode>() : nullptr;
	if (!GM || GM->Cap <= 0 || !Canvas) return;
	static const float Lv[3] = { 0.f, 0.22f, 1.f };
	const float v = Lv[GM->FrameIdx % 3];
	DrawRect(FLinearColor(v, v, v, 1.f), 0.f, Canvas->ClipY - 8.f, 8.f, 8.f);
}

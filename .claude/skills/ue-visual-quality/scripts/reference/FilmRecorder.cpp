// FilmRecorder.cpp -- REFERENCE (see FilmRecorder.h).
#include "FilmRecorder.h"

#include "Async/Async.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformProcess.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "UnrealClient.h"

namespace
{
	constexpr int32 MaxInFlight = 64;

	IFileHandle* OpenLog(const FString& Path, const TCHAR* Header)
	{
		IPlatformFile& PF = FPlatformFileManager::Get().GetPlatformFile();
		PF.CreateDirectoryTree(*FPaths::GetPath(Path));
		IFileHandle* F = PF.OpenWrite(*Path);
		if (F)
		{
			const FTCHARToUTF8 U(Header);
			F->Write(reinterpret_cast<const uint8*>(U.Get()), U.Length());
		}
		return F;
	}
}

FFilmRecorder::~FFilmRecorder()
{
	if (bActive) End(5.f);
}

void FFilmRecorder::WriteLine(IFileHandle* File, const FString& Line)
{
	if (!File) return;
	const FString L = Line + TEXT("\n");
	const FTCHARToUTF8 U(*L);
	File->Write(reinterpret_cast<const uint8*>(U.Get()), U.Length());
}

bool FFilmRecorder::Begin(const FString& InPrefix, const FString& InFramesDir)
{
	Prefix = InPrefix;
	FramesDir = InFramesDir;
	Index = 0;
	InFlight = MakeShared<TAtomic<int32>, ESPMode::ThreadSafe>(0);
	Written = MakeShared<TAtomic<int32>, ESPMode::ThreadSafe>(0);
	Failed = MakeShared<TAtomic<int32>, ESPMode::ThreadSafe>(0);

	Director = OpenLog(Prefix + TEXT("_director.csv"), TEXT("kind,frame,name\n"));
	Track = OpenLog(Prefix + TEXT("_track.csv"),
		TEXT("frame,subject_x0,subject_y0,subject_x1,subject_y1,cam_x,cam_y,cam_z,cam_pitch,cam_yaw,cam_roll,cam_fov,focus_dist,exposure\n"));
	if (!Director || !Track)
	{
		UE_LOG(LogTemp, Error, TEXT("FILM_PROBLEM cannot open the clip logs at %s"), *Prefix);
		return false;
	}
	if (!FramesDir.IsEmpty())
	{
		FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));   // load on the game thread
		FramesCsv = OpenLog(FramesDir / TEXT("frames.csv"), TEXT("frame,file\n"));
		CaptureHandle = UGameViewportClient::OnScreenshotCaptured().AddRaw(this, &FFilmRecorder::OnCaptured);
	}
	bActive = true;
	UE_LOG(LogTemp, Display, TEXT("FILM begin prefix=%s frames=%s"), *Prefix, FramesDir.IsEmpty() ? TEXT("-") : *FramesDir);
	return true;
}

void FFilmRecorder::Event(const FString& Name)
{
	if (bActive) WriteLine(Director, FString::Printf(TEXT("event,%d,%s"), Index, *Name));
}

void FFilmRecorder::Cut(const FString& ShotId)
{
	if (bActive) WriteLine(Director, FString::Printf(TEXT("cut,%d,%s"), Index, *ShotId));
}

void FFilmRecorder::Frame(const FMinimalViewInfo& View, const FBox2D& Box, float FocusDistCm, float Exposure)
{
	if (!bActive) return;
	const FString B = Box.bIsValid
		? FString::Printf(TEXT("%.1f,%.1f,%.1f,%.1f"), Box.Min.X, Box.Min.Y, Box.Max.X, Box.Max.Y)
		: FString(TEXT(",,,"));
	WriteLine(Track, FString::Printf(TEXT("%d,%s,%.2f,%.2f,%.2f,%.3f,%.3f,%.3f,%.3f,%.1f,%.3f"), Index, *B,
		View.Location.X, View.Location.Y, View.Location.Z, View.Rotation.Pitch, View.Rotation.Yaw, View.Rotation.Roll,
		View.FOV, FocusDistCm, Exposure));

	if (!FramesDir.IsEmpty())
	{
		// cap the frames in flight: the game waits rather than letting memory run away
		while (*InFlight >= MaxInFlight) FPlatformProcess::Sleep(0.001f);
		const FString File = FString::Printf(TEXT("f_%06d.png"), Index);
		Pending.Add(FramesDir / File);
		WriteLine(FramesCsv, FString::Printf(TEXT("%d,%s"), Index, *File));
		FScreenshotRequest::RequestScreenshot(bShowUI);   // captured when this frame's viewport draws (with the UI by default)
	}
	++Index;
}

void FFilmRecorder::OnCaptured(int32 Width, int32 Height, const TArray<FColor>& Pixels)
{
	if (Pending.Num() == 0) return;                 // a screenshot someone else asked for
	const FString Path = Pending[0];
	Pending.RemoveAt(0);
	++(*InFlight);
	TArray<FColor> Copy = Pixels;
	for (FColor& C : Copy) C.A = 255;               // captured alpha can be 0: keep the PNG opaque
	Async(EAsyncExecution::ThreadPool, [Path, Width, Height, Px = MoveTemp(Copy), InFlightRef = InFlight,
		WrittenRef = Written, FailedRef = Failed]()
	{
		IImageWrapperModule& M = FModuleManager::GetModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
		TSharedPtr<IImageWrapper> W = M.CreateImageWrapper(EImageFormat::PNG);
		bool bOk = W.IsValid() && W->SetRaw(Px.GetData(), Px.Num() * sizeof(FColor), Width, Height, ERGBFormat::BGRA, 8);
		if (bOk)
		{
			const TArray64<uint8>& Png = W->GetCompressed();
			bOk = FFileHelper::SaveArrayToFile(TArrayView64<const uint8>(Png.GetData(), Png.Num()), *Path);
		}
		++(*(bOk ? WrittenRef : FailedRef));
		--(*InFlightRef);
	});
}

bool FFilmRecorder::End(float TimeoutSeconds)
{
	if (!bActive) return false;
	bActive = false;
	const double Until = FPlatformTime::Seconds() + TimeoutSeconds;
	while (InFlight.IsValid() && *InFlight > 0 && FPlatformTime::Seconds() < Until) FPlatformProcess::Sleep(0.01f);
	if (CaptureHandle.IsValid()) UGameViewportClient::OnScreenshotCaptured().Remove(CaptureHandle);
	for (IFileHandle** F : {&Director, &Track, &FramesCsv})
	{
		if (*F) { (*F)->Flush(); delete *F; *F = nullptr; }
	}
	if (!MetaJson.IsEmpty()) FFileHelper::SaveStringToFile(MetaJson, *(Prefix + TEXT("_meta.json")));
	const int32 W = Written.IsValid() ? int32(*Written) : 0, Fl = Failed.IsValid() ? int32(*Failed) : 0;
	const bool bOk = FramesDir.IsEmpty() || (W == Index && Fl == 0 && Pending.Num() == 0);
	UE_LOG(LogTemp, Display, TEXT("FILM written=%d failed=%d frames=%d uncaptured=%d %s"), W, Fl, Index, Pending.Num(),
		bOk ? TEXT("ok") : TEXT("PROBLEM"));
	return bOk;
}

FBox2D FFilmRecorder::SubjectScreenBox(APlayerController* PC, const AActor* Subject)
{
	FBox2D Out(ForceInit);
	if (!PC || !Subject) return Out;
	const FBox B = Subject->GetComponentsBoundingBox(true);
	for (int32 i = 0; i < 8; ++i)
	{
		const FVector P((i & 1) ? B.Max.X : B.Min.X, (i & 2) ? B.Max.Y : B.Min.Y, (i & 4) ? B.Max.Z : B.Min.Z);
		FVector2D S;
		if (!PC->ProjectWorldLocationToScreen(P, S)) return FBox2D(ForceInit);   // behind the lens: not on screen
		Out += S;
	}
	return Out;
}

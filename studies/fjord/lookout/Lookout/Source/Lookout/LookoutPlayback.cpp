#include "LookoutPlayback.h"

#include "Engine/Engine.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderingThread.h"
#include "RHICommandList.h"
#include <SDL3/SDL.h>

FLookoutPlayback::FLookoutPlayback(const FString& Library, const FString& Folder, void* Window)
    : Target(Folder / TEXT("timing"))
{
    int32 Cap = 0;
    const TCHAR* Params = FCommandLine::Get();
    if (!FParse::Value(Params, TEXT("LookoutFPS="), Cap) || Cap < 1 || Cap > 360 ||
        !FParse::Value(Params, TEXT("LookoutSettle="), PreRoll) ||
        !FMath::IsFinite(PreRoll) || PreRoll < 1 || PreRoll > 600)
        UE_LOG(LogTemp, Fatal, TEXT("Invalid Lookout live interval"));
    auto Properties = SDL_GetWindowProperties(static_cast<SDL_Window*>(Window));
    Display = SDL_GetPointerProperty(Properties, SDL_PROP_WINDOW_WAYLAND_DISPLAY_POINTER, nullptr);
    Surface = SDL_GetPointerProperty(Properties, SDL_PROP_WINDOW_WAYLAND_SURFACE_POINTER, nullptr);
    if (!Display || !Surface) UE_LOG(LogTemp, Fatal, TEXT("Lookout requires a Wayland window"));
    Handle = FPlatformProcess::GetDllHandle(*Library);
    if (Handle) Mark = reinterpret_cast<FObserve>(FPlatformProcess::GetDllExport(Handle, TEXT("fjord_observe")));
    if (!Mark) UE_LOG(LogTemp, Fatal, TEXT("Missing Fjord presentation observer"));
    GEngine->SetMaxFPS(Cap);
}

FLookoutPlayback::~FLookoutPlayback()
{
    if (Frame)
    {
        ENQUEUE_RENDER_COMMAND(LookoutDrain)([Call = Mark](FRHICommandListImmediate& Commands)
        {
            Commands.EnqueueLambda([Call](FRHICommandListBase&)
            {
                if (!Call(nullptr)) UE_LOG(LogTemp, Fatal, TEXT("Failed to close Lookout timing"));
            });
            Commands.ImmediateFlush(EImmediateFlushType::FlushRHIThread);
        });
        FlushRenderingCommands();
    }
    if (Handle) FPlatformProcess::FreeDllHandle(Handle);
}

double FLookoutPlayback::Time()
{
    const double Now = FPlatformTime::Seconds();
    if (!Frame) Start = Now + PreRoll;
    return Now - Start;
}

bool FLookoutPlayback::Observe(FIntPoint Size, double Moment, double Duration, double Bearing, float Blink)
{
    if (Moment >= Duration + 0.75)
    {
        UE_LOG(LogTemp, Display, TEXT("Lookout playback %llu frames %d x %d bearing %.4f %.4f closures %d"),
            Frame, Size.X, Size.Y, Left, Right, Closures);
        return true;
    }
    if (Moment >= Duration + 0.25) return false;
    if (Moment >= 0. && Moment < Duration)
    {
        Left = FMath::Min(Left, Bearing);
        Right = FMath::Max(Right, Bearing);
        if (!Closed && Blink > 0.5f) ++Closures;
        Closed = Blink > 0.5f;
    }
    const FObservation Note{Display, Surface, nullptr, ++Frame, Moment, uint32(Size.X), uint32(Size.Y), 0};
    ENQUEUE_RENDER_COMMAND(LookoutFrame)([Note, Call = Mark, Path = Target](FRHICommandListImmediate& Commands)
    {
        Commands.EnqueueLambda([Note, Call, Path](FRHICommandListBase&)
        {
            FTCHARToUTF8 Directory(*Path);
            FObservation Data = Note;
            Data.Folder = Directory.Get();
            if (!Call(&Data)) UE_LOG(LogTemp, Fatal, TEXT("Failed to observe Lookout frame"));
        });
    });
    return false;
}

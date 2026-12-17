#include "FjordViewport.h"
#include "FjordScene.h"
#include "FjordBatch.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "GenericPlatform/GenericWindow.h"
#include "Misc/CoreDelegates.h"
#include "Widgets/SWindow.h"
#include <SDL3/SDL.h>
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/DefaultValueHelper.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"

namespace Fjord
{
static bool ReadTime(const FString& Text, double& Seconds)
{
    return FDefaultValueHelper::ParseDouble(Text, Seconds) && FMath::Abs(Seconds) < 1.e10;
}

static SDL_Window* WindowHandle(const TSharedPtr<SWindow>& Window)
{
    const auto Native = Window ? Window->GetNativeWindow() : nullptr;
    return Native ? static_cast<SDL_Window*>(Native->GetOSWindowHandle()) : nullptr;
}

static void Dismiss(const TSharedPtr<SWindow>& Window)
{
    auto* Handle = WindowHandle(Window);
    if (!Handle)
    {
        FPlatformMisc::RequestExit(false);
        return;
    }
    const SDL_WindowID Id = SDL_GetWindowID(Handle);
    Window->HideWindow();
    const double Deadline = FPlatformTime::Seconds() + 0.5;
    FTSTicker::GetCoreTicker().AddTicker(TEXT("FjordDismiss"), 0.f, [Id, Deadline](float)
    {
        auto* Current = SDL_GetWindowFromID(Id);
        if (!Current || (SDL_GetWindowFlags(Current) & SDL_WINDOW_HIDDEN))
        {
            UE_LOG(LogTemp, Display, TEXT("Fjord window hidden"));
        }
        else if (FPlatformTime::Seconds() < Deadline)
        {
            return true;
        }
        FPlatformMisc::RequestExit(false);
        return false;
    });
}

struct FStream
{
    TUniquePtr<FScene> Scene;
    FObject Direction;
    FString Pack;
    FString Folder;
    void* Display = nullptr;
    void* Surface = nullptr;
    FIntPoint Size = FIntPoint::ZeroValue;
    double Start = 0.;
    double Offset = 0.;
    double Moment = 0.;
    bool Paused = false;
    bool Dirty = true;
    uint64 Frame = 0;
    bool Failed = false;

    void Update(FCommands& Commands, FViewport* Window);
    void Choose(const FString& Cue);
    void Press(const FString& Key);
    double Time() const;
    double Rate() const;
    void Close(FCommands& Commands);
};

double FStream::Rate() const
{
    return Direction->GetBoolField(TEXT("gentle")) ? 0.48 : 1.;
}

double FStream::Time() const
{
    return Offset + (Paused ? 0. : (FPlatformTime::Seconds() - Start) * Rate());
}

void FStream::Choose(const FString& Cue)
{
    Direction->SetStringField(TEXT("cue"), Cue);
    if (Cue.IsEmpty())
        Direction->SetNumberField(TEXT("moment"), (FDateTime::UtcNow() - FDateTime(2026, 1, 1)).GetTotalSeconds() * Rate());
    else
        Direction->RemoveField(TEXT("moment"));
    Offset = 0.;
    Paused = false;
    Dirty = true;
    Start = FPlatformTime::Seconds();
}

void FStream::Press(const FString& Key)
{
    if (!Scene) return;
    if (Key == TEXT("0")) return Choose({});
    if (const FString* Cue = Scene->Cues.Find(Key)) return Choose(*Cue);
    Offset = Time();
    Start = FPlatformTime::Seconds();
    if (Key == TEXT("spacebar"))
    {
        Paused = !Paused;
        return;
    }
    const TCHAR* Field = nullptr;
    if (Key == TEXT("c")) Field = TEXT("locked");
    if (Key == TEXT("n")) Field = TEXT("natural");
    if (Key == TEXT("m")) Field = TEXT("gentle");
    if (Key == TEXT("d")) Field = TEXT("dim");
    if (Field)
    {
        Direction->SetBoolField(Field, !Direction->GetBoolField(Field));
        Dirty = true;
    }
}

void FStream::Update(FCommands& Commands, FViewport* Window)
{
    if (Failed) return;
    FRHITexture* Target = Window->GetRenderTargetTexture();
    if (!Target) return;
    if (!Scene)
    {
        Scene = MakeUnique<FScene>();
        Scene->Open(Commands, Pack, true);
        Direction = Settings(MakeShared<FJsonObject>());
        FString Cue;
        FParse::Value(FCommandLine::Get(), TEXT("FjordCue="), Cue);
        if (!Cue.IsEmpty() && !Scene->Cues.FindKey(Cue))
        {
            Failed = true;
            UE_LOG(LogTemp, Error, TEXT("Unknown Fjord cue"));
            FPlatformMisc::RequestExitWithStatus(false, 2);
            return;
        }
        Direction->SetBoolField(TEXT("gentle"), FParse::Param(FCommandLine::Get(), TEXT("FjordGentle")));
        Choose(Cue);
        FString Origin;
        FString At;
        const bool HasOrigin = FParse::Value(FCommandLine::Get(), TEXT("FjordMoment="), Origin);
        const bool HasAt = FParse::Value(FCommandLine::Get(), TEXT("FjordAt="), At);
        if ((HasOrigin && !ReadTime(Origin, Moment)) || (HasAt && !ReadTime(At, Offset)))
        {
            Failed = true;
            UE_LOG(LogTemp, Error, TEXT("Expected FjordMoment and FjordAt in world seconds"));
            FPlatformMisc::RequestExitWithStatus(false, 2);
            return;
        }
        if (HasOrigin) Direction->SetNumberField(TEXT("moment"), Moment);
        Paused = FParse::Param(FCommandLine::Get(), TEXT("FjordPaused"));
        Direction->SetBoolField(TEXT("locked"), FParse::Param(FCommandLine::Get(), TEXT("FjordLocked")));
        Direction->SetBoolField(TEXT("natural"), FParse::Param(FCommandLine::Get(), TEXT("FjordNatural")));
        Direction->SetBoolField(TEXT("dim"), FParse::Param(FCommandLine::Get(), TEXT("FjordDim")));
    }
    if (Dirty || Size != Target->GetDesc().Extent)
    {
        Size = Target->GetDesc().Extent;
        Direction->SetNumberField(TEXT("width"), Size.X);
        Direction->SetNumberField(TEXT("height"), Size.Y);
        auto Origin = Scene->Director.Request("direct", Encode(Direction)).Text();
        Moment = FCString::Atod(*Origin);
        Dirty = false;
        UE_LOG(LogTemp, Display, TEXT("Fjord window %dx%d"), Size.X, Size.Y);
    }
    const double At = Time();
    Scene->Paint(Commands, Scene->Sample(At));
    Scene->Display(Commands, Target);
    if (Display)
    {
        FObservation Note{Display, Surface, nullptr, ++Frame, Moment + At, uint32(Size.X), uint32(Size.Y), uint32(Scene->Plan.Paths)};
        Commands.EnqueueLambda([Note, Observe = Scene->Director.Observe, Path = Folder](FRHICommandListBase&) mutable
        {
            FTCHARToUTF8 Dir(*Path);
            Note.Folder = Dir.Get();
            verify(Observe(&Note));
        });
    }
}

void FStream::Close(FCommands& Commands)
{
    if (!Scene) return;
    if (Frame)
    {
        Commands.EnqueueLambda([Observe = Scene->Director.Observe](FRHICommandListBase&)
        {
            verify(Observe(nullptr));
        });
        Commands.ImmediateFlush(EImmediateFlushType::FlushRHIThread);
    }
    UE_LOG(LogTemp, Display, TEXT("Fjord exit pipelines=%d"), Scene->Pipelines.Num());
    Scene.Reset();
}
}

void UFjordViewport::Draw(FViewport* Window, FCanvas* Canvas)
{
    if (bFinished || !GIsRunning) return;
    if (Batch) return Record();
    if (Stream)
    {
        ENQUEUE_RENDER_COMMAND(FjordFrame)([State = Stream, Window](FRHICommandListImmediate& Commands)
        {
            State->Update(Commands, Window);
        });
        return;
    }
    FString Pack;
    if (!FParse::Value(FCommandLine::Get(), TEXT("FjordPack="), Pack) || !FPaths::FileExists(Pack))
    {
        bFinished = true;
        UE_LOG(LogTemp, Error, TEXT("Supply -FjordPack with an existing scene pack"));
        FPlatformMisc::RequestExitWithStatus(false, 2);
        return;
    }
    FString JobFile;
    if (FParse::Value(FCommandLine::Get(), TEXT("FjordJob="), JobFile))
    {
        FString Text;
        TArray<TSharedPtr<FJsonValue>> Jobs;
        if (!FFileHelper::LoadFileToString(Text, *JobFile) ||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Jobs) || Jobs.IsEmpty())
        {
            bFinished = true;
            UE_LOG(LogTemp, Error, TEXT("Supply -FjordJob with a nonempty JSON array of shots"));
            FPlatformMisc::RequestExitWithStatus(false, 2);
            return;
        }
        Batch = MakeShared<Fjord::FBatch, ESPMode::ThreadSafe>(Pack, MoveTemp(Jobs));
        FCoreDelegates::OnEnginePreExit.AddUObject(this, &UFjordViewport::Finish);
        return Record();
    }
    Stream = MakeShared<Fjord::FStream, ESPMode::ThreadSafe>();
    Stream->Pack = Pack;
    if (FParse::Param(FCommandLine::Get(), TEXT("FjordFullscreen")))
    {
        auto* Native = Fjord::WindowHandle(GetWindow());
        const SDL_WindowID Id = SDL_GetWindowID(Native);
        FIntPoint Initial = FIntPoint::ZeroValue;
        SDL_GetWindowPosition(Native, &Initial.X, &Initial.Y);
        TWeakObjectPtr<UFjordViewport> View(this);
        FTSTicker::GetCoreTicker().AddTicker(TEXT("FjordFullscreen"), 0.f, [Id, View, Initial, Frames = 0](float) mutable
        {
            auto* Current = SDL_GetWindowFromID(Id);
            if (!View.IsValid() || View->bFinished || !Current) return false;
            if (SDL_GetWindowFlags(Current) & SDL_WINDOW_HIDDEN) return false;
            FIntPoint Position = Initial;
            SDL_GetWindowPosition(Current, &Position.X, &Position.Y);
            if (Position == Initial && ++Frames < 12) return true;
            if (!SDL_SetWindowFullscreen(Current, true))
                UE_LOG(LogTemp, Warning, TEXT("Fjord fullscreen request failed"));
            return false;
        });
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("FjordFeedback="), Stream->Folder))
    {
        auto* Native = Fjord::WindowHandle(GetWindow());
        auto Properties = SDL_GetWindowProperties(Native);
        Stream->Display = SDL_GetPointerProperty(Properties, SDL_PROP_WINDOW_WAYLAND_DISPLAY_POINTER, nullptr);
        Stream->Surface = SDL_GetPointerProperty(Properties, SDL_PROP_WINDOW_WAYLAND_SURFACE_POINTER, nullptr);
        checkf(Stream->Display && Stream->Surface, TEXT("Fjord feedback requires a Wayland window"));
    }
    int32 Fps = 60;
    FParse::Value(FCommandLine::Get(), TEXT("FjordFPS="), Fps);
    GEngine->SetMaxFPS(FMath::Clamp(Fps, 1, 360));
    FCoreDelegates::OnEnginePreExit.AddUObject(this, &UFjordViewport::Finish);
    ENQUEUE_RENDER_COMMAND(FjordStart)([State = Stream, Window](FRHICommandListImmediate& Commands)
    {
        State->Update(Commands, Window);
    });
}

bool UFjordViewport::InputKey(const FInputKeyEventArgs& EventArgs)
{
    if (EventArgs.Event == IE_Pressed && Stream)
    {
        if (EventArgs.Key == EKeys::Escape)
        {
            Finish();
            Fjord::Dismiss(GetWindow());
            return true;
        }
        FString Key = EventArgs.Key.GetFName().ToString().ToLower();
        if (EventArgs.Key == EKeys::Zero) Key = TEXT("0");
        if (EventArgs.Key == EKeys::One) Key = TEXT("1");
        if (EventArgs.Key == EKeys::Two) Key = TEXT("2");
        if (EventArgs.Key == EKeys::Three) Key = TEXT("3");
        if (EventArgs.Key == EKeys::Four) Key = TEXT("4");
        if (EventArgs.Key == EKeys::Five) Key = TEXT("5");
        if (EventArgs.Key == EKeys::Six) Key = TEXT("6");
        ENQUEUE_RENDER_COMMAND(FjordKey)([State = Stream, Key](FRHICommandListImmediate&)
        {
            State->Press(Key);
        });
        return true;
    }
    return Super::InputKey(EventArgs);
}

void UFjordViewport::Record()
{
    constexpr uint64 StartupFrames = 16;
    if (GFrameCounter < StartupFrames || LastRecordingFrame == GFrameCounter) return;
    LastRecordingFrame = GFrameCounter;
    bool Complete = false;
    ENQUEUE_RENDER_COMMAND(FjordRecord)([State = Batch, &Complete](FRHICommandListImmediate& Commands)
    {
        Complete = State->Advance(Commands);
    });
    FlushRenderingCommands();
    if (Complete)
    {
        Finish();
        FPlatformMisc::RequestExit(false);
    }
}

void UFjordViewport::Finish()
{
    if (!Stream && !Batch) return;
    bFinished = true;
    ENQUEUE_RENDER_COMMAND(FjordClose)([State = MoveTemp(Stream), Recording = MoveTemp(Batch)](FRHICommandListImmediate& Commands)
    {
        if (State) State->Close(Commands);
        if (Recording) Recording->Close(Commands);
    });
    FlushRenderingCommands();
}

void UFjordViewport::CloseRequested(FViewport* Window)
{
    Finish();
    Super::CloseRequested(Window);
}

void UFjordViewport::BeginDestroy()
{
    Finish();
    Super::BeginDestroy();
}

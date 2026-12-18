#include "FjordBatch.h"
#include "FjordClock.h"
#include "Async/ParallelFor.h"
#include "HAL/PlatformFileManager.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include <cstdio>

namespace Fjord
{
FObject Settings(const FObject& Job)
{
    auto Spec = Parse(TEXT(R"({"width":1920,"height":1080,"cue":"gathering","seed":9801,"samples":4,
        "panels":[],"locked":false,"gentle":false,"dim":false,"natural":false,"fps":60,"at":0,
        "frames":1,"warmup":0,"paced":false,"exposures":1,"shutter":168})"));
    Spec->Values.Append(Job->Values);
    Spec->SetNumberField(TEXT("limit"), GetMax2DTextureDimension());
    return Spec;
}

static TUniquePtr<IFileHandle> Table(const FObject& Job)
{
    FString Path;
    if (!Job->TryGetStringField(TEXT("csv"), Path)) return {};
    TUniquePtr<IFileHandle> File(FPlatformFileManager::Get().GetPlatformFile().OpenWrite(*Path, false, true));
    checkf(File, TEXT("Could not open flight output"));
    return File;
}

static void Write(IFileHandle& File, const FString& Text)
{
    FTCHARToUTF8 Bytes(*Text);
    verify(File.Write(reinterpret_cast<const uint8*>(Bytes.Get()), Bytes.Length()));
}

struct FExposure
{
    const int32 Samples;
    const double Angle;
    int32 Index = 0;
    TArray<FLinearColor> Light;

    explicit FExposure(const FObject& Shot)
        : Samples(Shot->GetIntegerField(TEXT("exposures")))
        , Angle(Shot->GetNumberField(TEXT("shutter")))
    {
        check(Samples >= 1 && Samples <= 32 && Angle > 0. && Angle <= 360.);
        checkf(Samples == 1 ||
            (!Shot->HasField(TEXT("csv")) && !Shot->GetBoolField(TEXT("paced")) &&
             Shot->GetIntegerField(TEXT("warmup")) == 0 &&
             (Shot->HasField(TEXT("raw")) ||
              (Shot->HasField(TEXT("png")) && Shot->GetIntegerField(TEXT("frames")) == 1))),
            TEXT("Multiple exposures require an unpaced recording or still without a timing table or warmup"));
    }

    double Offset() const
    {
        return ((Index + 0.5) / Samples - 0.5) * Angle / 360.;
    }

    bool Resolve(TArray<FColor>& Pixels)
    {
        if (Samples == 1) return true;
        const int32 Size = Pixels.Num();
        if (Index == 0) Light.SetNumUninitialized(Size);
        const bool Last = Index + 1 == Samples;
        const float Weight = 1.f / Samples;
        constexpr int32 Block = 16384;
        ParallelFor(FMath::DivideAndRoundUp(Size, Block), [&](int32 Chunk)
        {
            const int32 Begin = Chunk * Block;
            const int32 End = FMath::Min(Begin + Block, Size);
            for (int32 I = Begin; I < End; ++I)
            {
                const auto Value = FLinearColor::FromSRGBColor(Pixels[I]);
                if (Index == 0) Light[I] = Value;
                else Light[I] += Value;
                if (Last) Light[I] *= Weight;
            }
            if (Last)
                ConvertFLinearColorsToFColorSRGB(Light.GetData() + Begin, Pixels.GetData() + Begin, End - Begin);
        });
        Index = Last ? 0 : Index + 1;
        return Last;
    }
};

struct FTake
{
    FObject Shot;
    FExposure Exposure;
    double Moment;
    int32 Warmup;
    int32 Frame;
    int32 Count;
    double Fps;
    double Base;
    double Rate;
    bool Paced;
    TUniquePtr<IFileHandle> Record;
    std::FILE* Video = nullptr;
    FString Image;
    FClock Clock;
    double Origin;
    double Next;
    double Prior;

    FTake(FScene& Scene, const FObject& Job);
    ~FTake();
    void Step(FCommands& Commands, FScene& Scene);
};

FTake::FTake(FScene& Scene, const FObject& Job)
    : Shot(Settings(Job))
    , Exposure(Shot)
    , Moment(FCString::Atod(*Scene.Director.Request("direct", Encode(Shot)).Text()))
    , Warmup(Shot->GetIntegerField(TEXT("warmup")))
    , Frame(-Warmup)
    , Count(Shot->GetIntegerField(TEXT("frames")))
    , Fps(Shot->GetNumberField(TEXT("fps")))
    , Base(Shot->GetNumberField(TEXT("at")))
    , Rate(Shot->GetBoolField(TEXT("gentle")) ? 0.48 : 1.)
    , Paced(Shot->GetBoolField(TEXT("paced")))
    , Record(Table(Job))
{
    check(Count > 0 && Warmup >= 0 && Fps > 0 && Fps <= 360);
    FString Raw;
    if (Job->TryGetStringField(TEXT("raw"), Raw))
    {
        Video = std::fopen(TCHAR_TO_UTF8(*Raw), "wb");
        checkf(Video, TEXT("Could not open flight recording"));
    }
    Job->TryGetStringField(TEXT("png"), Image);
    if (Record)
        Write(*Record, TEXT("frame,world_s,elapsed_ms,interval_ms,work_ms,plan_ms,submit_ms,gpu_ms,paths,draws,buffer_w,buffer_h\n"));
    Next = Prior = Origin = FPlatformTime::Seconds();
}

FTake::~FTake()
{
    if (Video) verify(std::fclose(Video) == 0);
}

void FTake::Step(FCommands& Commands, FScene& Scene)
{
    if (Frame == 0) Next = Prior = Origin = FPlatformTime::Seconds();
    double Delay = Next - FPlatformTime::Seconds();
    if (Paced && Delay > 0) FPlatformProcess::SleepNoStats(Delay);
    double Start = FPlatformTime::Seconds();
    Next = (Start >= Next + 2. / Fps ? Start : Next) + 1. / Fps;
    double At = Base + Rate * (Frame < 0 ? Frame + Warmup : Frame) / Fps;
    if (Exposure.Samples > 1) At += Rate * Exposure.Offset() / Fps;
    const uint8* Uniforms = Scene.Sample(At);
    double Planned = FPlatformTime::Seconds();
    Clock.Begin(Commands);
    Scene.Paint(Commands, Uniforms);
    Clock.Submit(Commands);
    double Queued = FPlatformTime::Seconds();
    double Gpu = Clock.Wait();
    const double End = FPlatformTime::Seconds();
    if (Frame >= 0 && Record)
    {
        const auto& Plan = Scene.Plan;
        Write(*Record, FString::Printf(TEXT("%d,%.7f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%d,%d,%d,%d\n"),
            Frame, Moment + At, 1000 * (End - Origin), 1000 * (End - Prior), 1000 * (End - Start),
            1000 * (Planned - Start), 1000 * (Queued - Planned), Gpu, Plan.Paths,
            Plan.Draws, Plan.Buffer.X, Plan.Buffer.Y));
    }
    Prior = End;
    if (Frame >= 0 && (Video || (Frame == Count - 1 && !Image.IsEmpty())))
    {
        auto Pixels = Scene.Capture(Commands, Shot);
        if (!Exposure.Resolve(Pixels)) return;
        if (Frame == Count - 1 && !Image.IsEmpty())
        {
            TArray64<uint8> PNG;
            FImageUtils::PNGCompressImageArray(Shot->GetIntegerField(TEXT("width")),
                Shot->GetIntegerField(TEXT("height")), Pixels, PNG);
            verify(FFileHelper::SaveArrayToFile(PNG, *Image));
        }
        if (Video)
        {
            for (auto& Pixel : Pixels) Swap(Pixel.R, Pixel.B);
            verify(std::fwrite(Pixels.GetData(), sizeof(FColor), Pixels.Num(), Video) == size_t(Pixels.Num()));
        }
    }
    ++Frame;
}

FBatch::FBatch(const FString& Path, TArray<TSharedPtr<FJsonValue>>&& Requests)
    : Pack(Path), Jobs(MoveTemp(Requests))
{
}

FBatch::~FBatch() = default;

bool FBatch::Advance(FCommands& Commands)
{
    if (!Scene)
    {
        Scene = MakeUnique<FScene>();
        Scene->Open(Commands, Pack);
    }
    if (!Take) Take = MakeUnique<FTake>(*Scene, Jobs[Index]->AsObject());
    constexpr int32 FramesPerTick = 24;
    for (int32 Step = 0; Step < FramesPerTick && Take->Frame < Take->Count; ++Step)
        Take->Step(Commands, *Scene);
    if (Take->Frame < Take->Count) return false;
    const int32 Count = Take->Count;
    Take.Reset();
    UE_LOG(LogTemp, Display, TEXT("Fjord complete frames=%d paths=%d draws=%d"), Count, Scene->Plan.Paths, Scene->Plan.Draws);
    return ++Index == Jobs.Num();
}

void FBatch::Close(FCommands& Commands)
{
    Commands.SubmitAndBlockUntilGPUIdle();
    Take.Reset();
    Scene.Reset();
}
}

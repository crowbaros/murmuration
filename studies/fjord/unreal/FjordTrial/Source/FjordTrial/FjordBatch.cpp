#include "FjordBatch.h"
#include "FjordClock.h"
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
        "frames":1,"warmup":0,"paced":false})"));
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

void Run(FCommands& Commands, FScene& Scene, const FObject& Job)
{
    const auto Shot = Settings(Job);
    const auto OriginText = Scene.Director.Request("direct", Encode(Shot)).Text();
    const double Moment = FCString::Atod(*OriginText);
    const int32 Warmup = Shot->GetIntegerField(TEXT("warmup"));
    const int32 Count = Shot->GetIntegerField(TEXT("frames"));
    const double Fps = Shot->GetNumberField(TEXT("fps"));
    const double Base = Shot->GetNumberField(TEXT("at"));
    const double Rate = Shot->GetBoolField(TEXT("gentle")) ? 0.48 : 1.;
    const bool Paced = Shot->GetBoolField(TEXT("paced"));
    check(Count > 0 && Warmup >= 0 && Fps > 0 && Fps <= 360);
    auto Record = Table(Job);
    FString Raw;
    std::FILE* Video = nullptr;
    if (Job->TryGetStringField(TEXT("raw"), Raw))
    {
        Video = std::fopen(TCHAR_TO_UTF8(*Raw), "wb");
        checkf(Video, TEXT("Could not open flight recording"));
    }
    FString Image;
    Job->TryGetStringField(TEXT("png"), Image);
    if (Record)
        Write(*Record, TEXT("frame,world_s,elapsed_ms,interval_ms,work_ms,plan_ms,submit_ms,gpu_ms,paths,draws,buffer_w,buffer_h\n"));
    FClock Clock;
    double Origin = FPlatformTime::Seconds();
    double Next = Origin;
    double Prior = Origin;
    for (int32 Frame = -Warmup; Frame < Count; ++Frame)
    {
        if (Frame == 0) Next = Prior = Origin = FPlatformTime::Seconds();
        double Delay = Next - FPlatformTime::Seconds();
        if (Paced && Delay > 0) FPlatformProcess::SleepNoStats(Delay);
        double Start = FPlatformTime::Seconds();
        Next = (Start >= Next + 2. / Fps ? Start : Next) + 1. / Fps;
        double At = Base + Rate * (Frame < 0 ? Frame + Warmup : Frame) / Fps;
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
    }
    if (Video) verify(std::fclose(Video) == 0);
    UE_LOG(LogTemp, Display, TEXT("Fjord complete frames=%d paths=%d draws=%d"), Count, Scene.Plan.Paths, Scene.Plan.Draws);
}
}

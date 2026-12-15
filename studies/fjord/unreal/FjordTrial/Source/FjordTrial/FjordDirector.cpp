#include "FjordScene.h"
#include "HAL/PlatformProcess.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace Fjord
{
FString FReply::Text() const
{
    FUTF8ToTCHAR Converted(reinterpret_cast<const ANSICHAR*>(Data), FMath::Abs(Length));
    return FString(Converted.Length(), Converted.Get());
}

FDirector::FDirector()
{
    const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Binaries/Linux/libfjord_unreal.so"));
    Library = FPlatformProcess::GetDllHandle(*Path);
    checkf(Library, TEXT("Missing Fjord bridge"));
    Call = reinterpret_cast<FCall>(FPlatformProcess::GetDllExport(Library, TEXT("fjord_call")));
    Observe = reinterpret_cast<FObserve>(FPlatformProcess::GetDllExport(Library, TEXT("fjord_observe")));
    checkf(Call && Observe, TEXT("Missing flight entry point"));
}

FDirector::~FDirector()
{
    Request("close");
    FPlatformProcess::FreeDllHandle(Library);
}

FReply FDirector::Request(const char* Method, const FString& Text, int32 Group, int32 Stream, double At) const
{
    FReply Reply = Call(Method, TCHAR_TO_UTF8(*Text), Group, Stream, At);
    checkf(Reply.Length >= 0, TEXT("Fjord request failed: %s"), *Reply.Text());
    return Reply;
}

FObject Parse(const FString& Text)
{
    FObject Result;
    verify(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Result));
    return Result;
}

FString Encode(const FObject& Object)
{
    FString Text;
    verify(FJsonSerializer::Serialize(Object.ToSharedRef(), TJsonWriterFactory<>::Create(&Text)));
    return Text;
}

FIntPoint Pair(const FObject& Object, const TCHAR* Key)
{
    const auto& Values = Object->GetArrayField(Key);
    return FIntPoint(Values[0]->AsNumber(), Values[1]->AsNumber());
}

void FPlan::Read(const FReply& Reply, int32 UniformSize)
{
    if (Description.Num() != Reply.Length || FMemory::Memcmp(Reply.Data, Description.GetData(), Reply.Length) != 0)
    {
        Description.Reset();
        Description.Append(Reply.Data, Reply.Length);
        const FObject Metadata = Parse(Reply.Text());
        Paths = Metadata->GetIntegerField(TEXT("paths"));
        Draws = Metadata->GetIntegerField(TEXT("draws"));
        Buffer = Pair(Metadata, TEXT("buffer"));
        Passes.Reset();
        int32 Actual = 0;
        for (const auto& Layer : Metadata->GetArrayField(TEXT("passes")))
        {
            const auto& Source = Layer->AsObject();
            FPass& Pass = Passes.AddDefaulted_GetRef();
            Pass.Name = FName(Source->GetStringField(TEXT("name")));
            Pass.Size = Pair(Source, TEXT("size"));
            Pass.Depth = Source->GetBoolField(TEXT("depth"));
            Pass.Mips = Source->GetBoolField(TEXT("mips"));
            Pass.Samples = Source->GetIntegerField(TEXT("samples"));
            Pass.Panel = -1;
            Source->TryGetNumberField(TEXT("panel"), Pass.Panel);
            Pass.Target = FName(Pass.Name, Pass.Panel + 1);
            for (const auto& Item : Source->GetArrayField(TEXT("draws")))
            {
                const auto& Values = Item->AsObject();
                FDraw& Draw = Pass.Draws.AddDefaulted_GetRef();
                Draw.Shader = FName(Values->GetStringField(TEXT("shader")));
                Draw.Mesh = FName(Values->GetStringField(TEXT("mesh")));
                Draw.Mode = FName(Values->GetStringField(TEXT("mode")));
                Draw.Count = -1;
                Values->TryGetNumberField(TEXT("count"), Draw.Count);
                ++Actual;
            }
        }
        check(Actual == Draws);
    }
    check(Reply.UniformBytes == int64(Draws) * UniformSize);
}
}

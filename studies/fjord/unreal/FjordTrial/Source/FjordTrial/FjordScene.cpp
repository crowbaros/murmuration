#include "FjordScene.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHIStaticStates.h"

namespace Fjord
{
static FBufferRHIRef Buffer(FCommands& Commands, FReply Data, int32 IndexSize)
{
    auto Spec = IndexSize ? FRHIBufferCreateDesc::CreateIndex(TEXT("FjordFaces"), Data.Length, IndexSize)
        : FRHIBufferCreateDesc::CreateVertex(TEXT("FjordPoints"), Data.Length);
    Spec.AddUsage(BUF_Static).SetInitialState(ERHIAccess::VertexOrIndexBuffer).SetInitActionInitializer();
    FRHIBufferInitializer BufferData = Commands.CreateBufferInitializer(Spec);
    BufferData.WriteData(Data.Data, Data.Length);
    return BufferData.Finalize();
}

void FScene::Open(FCommands& Commands, const FString& Pack, bool Live)
{
    const double Started = FPlatformTime::Seconds();
    check(RHIGetInterfaceType() == ERHIInterfaceType::Vulkan);
    FObject Meta = Parse(Director.Request("open", Pack).Text());
    Hash = Meta->GetStringField(TEXT("hash"));
    UniformSize = Meta->GetIntegerField(TEXT("uniform_bytes"));
    FString Manifest;
    verify(FFileHelper::LoadFileToString(Manifest, *(FPaths::ProjectContentDir() / TEXT("Fjord/layout.json"))));
    const auto Layout = Parse(Manifest);
    check(UniformSize == Layout->GetIntegerField(TEXT("size")));
    for (const auto& Entry : Layout->GetObjectField(TEXT("programs"))->Values)
    {
        Materials.Add(FName(*Entry.Key)).Load(*Entry.Key, Entry.Value->AsObject(),
            Meta->GetObjectField(TEXT("formats")), UniformSize);
    }
    Prepare(Commands, Meta);
    for (const auto& Entry : Meta->GetObjectField(TEXT("meshes"))->Values)
    {
        auto& Shapes = Models.Add(FName(*Entry.Key));
        for (const auto& Shape : Entry.Value->AsArray())
        {
            int32 Index = Shapes.Num();
            FMesh& Mesh = Shapes.AddDefaulted_GetRef();
            const auto& Spec = Shape->AsObject();
            Mesh.Count = Spec->GetIntegerField(TEXT("count"));
            Mesh.Instances = Spec->GetIntegerField(TEXT("instances"));
            for (int32 Slot = 0; Slot < Spec->GetIntegerField(TEXT("streams")); ++Slot)
            {
                Mesh.Streams.Add(Buffer(Commands, Director.Request("geometry", *Entry.Key, Index, Slot), 0));
            }
            if (Spec->GetBoolField(TEXT("indexed")))
            {
                auto Data = Director.Request("geometry", *Entry.Key, Index, -1);
                int32 Width = Spec->GetBoolField(TEXT("short")) ? 2 : 4;
                check(Mesh.Count * Width == Data.Length);
                Mesh.Index = Buffer(Commands, Data, Width);
                uint32 Last = 0;
                for (int32 I = 0; I < Mesh.Count; ++I)
                {
                    uint32 Point = Width == 2 ? reinterpret_cast<const uint16*>(Data.Data)[I]
                        : reinterpret_cast<const uint32*>(Data.Data)[I];
                    Last = FMath::Max(Point, Last);
                }
                Mesh.Vertices = Last + 1;
            }
        }
    }
    Director.Request("release");
    if (Live)
    {
        for (const auto& Cue : Meta->GetObjectField(TEXT("cues"))->Values)
        {
            Cues.Add(FString(*Cue.Key).ToLower(), Cue.Value->AsString());
        }
        for (const auto& Item : Meta->GetArrayField(TEXT("pipelines")))
        {
            const auto& Key = Item->AsArray();
            FName Name(Key[0]->AsString());
            FName Mode(Key[1]->AsString());
            const bool Depth = Key[2]->AsBool();
            const int32 Samples = Key[3]->AsNumber();
            FLayer Scratch;
            Scratch.Create(Commands, FIntPoint(4, 4), Depth, Samples, false);
            Scratch.Begin(Commands);
            Materials.FindChecked(Name).Bind(Commands, Mode, Depth);
            Scratch.Finish(Commands);
            Pipelines.Add(MakeTuple(Name, Mode, Depth, Samples));
        }
        UE_LOG(LogTemp, Display, TEXT("Fjord prepared pipelines=%d"), Pipelines.Num());
    }
    Commands.SubmitAndBlockUntilGPUIdle();
    UE_LOG(LogTemp, Display, TEXT("Fjord ready pack=%s materials=%d models=%d loaded_ms=%.3f"),
        *Hash, Materials.Num(), Models.Num(), 1000. * (FPlatformTime::Seconds() - Started));
}

void FMesh::Draw(FCommands& Commands, EPrimitiveType Type, int32 Override) const
{
    const int32 Copies = Override >= 0 ? Override : Instances;
    if (Copies == 0) return;
    for (int32 Slot = 0; Slot < Streams.Num(); ++Slot)
    {
        Commands.SetStreamSource(Slot, Streams[Slot], 0);
    }
    int32 Primitives = Type == PT_TriangleStrip ? Count - 2 : Count / 3;
    if (Index)
        Commands.DrawIndexedPrimitive(Index, 0, 0, Vertices, 0, Primitives, Copies);
    else
        Commands.DrawPrimitive(0, Primitives, Copies);
}

void FScene::Resize(FCommands& Commands)
{
    for (auto It = Targets.CreateIterator(); It; ++It)
    {
        const FLayer& Layer = It.Value();
        const FPass* Spec = Plan.Passes.FindByPredicate([&It](const FPass& Pass) { return Pass.Target == It.Key(); });
        if (!Spec || Spec->Size != Layer.Size || (Spec->Samples > 1) != Layer.Multisample.IsValid() ||
            Spec->Depth != Layer.Depth.IsValid() || Spec->Mips != !Layer.Sources.IsEmpty())
        {
            It.RemoveCurrent();
        }
    }
    for (const FPass& Pass : Plan.Passes)
    {
        if (!Targets.Contains(Pass.Target))
        {
            Targets.Add(Pass.Target).Create(Commands, Pass.Size, Pass.Depth, Pass.Samples, Pass.Mips);
        }
    }
}

void FScene::Parameters(FCommands& Commands, FRHIGraphicsShader* Shader, const TArray<FName>& Slots,
    const uint8* Uniforms, int32 Panel)
{
    if (Slots.IsEmpty()) return;
    auto& Params = Commands.GetScratchShaderParameters();
    for (int32 Index = 0; Index < Slots.Num(); ++Index)
    {
        const FName Name = Slots[Index];
        if (Name == TEXT("uniforms"))
            Params.SetShaderParameter(0, 0, UniformSize, Uniforms);
        else if (Name == TEXT("clamp"))
            Params.SetShaderSampler(Index, TStaticSamplerState<SF_Trilinear>::GetRHI());
        else if (Name == TEXT("repeat"))
            Params.SetShaderSampler(Index, TStaticSamplerState<SF_Trilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI());
        else
        {
            const FLayer* Layer = Targets.Find(FName(Name, Panel + 1));
            if (!Layer) Layer = Targets.Find(Name);
            Params.SetShaderTexture(Index, Layer ? Layer->Image : Pictures.FindChecked(Name));
        }
    }
    Commands.SetBatchedShaderParameters(Shader, Params);
}

const uint8* FScene::Sample(double At)
{
    const FReply Frame = Director.Request("sample", {}, 0, 0, At);
    Plan.Read(Frame, UniformSize);
    return Frame.Uniforms;
}

void FScene::Paint(FCommands& Commands, const uint8* Block)
{
    Resize(Commands);
    for (const FPass& Pass : Plan.Passes)
    {
        FLayer& Layer = Targets.FindChecked(Pass.Target);
        Layer.Begin(Commands);
        for (const FDraw& Draw : Pass.Draws)
        {
            const FMaterial& Material = Materials.FindChecked(Draw.Shader);
            if (!Pipelines.IsEmpty()) Pipelines.Add(MakeTuple(Draw.Shader, Draw.Mode, Pass.Depth, Pass.Samples));
            Material.Bind(Commands, Draw.Mode, Pass.Depth);
            Parameters(Commands, Material.Vertex, Material.VertexSlots, Block, Pass.Panel);
            Parameters(Commands, Material.Pixel, Material.PixelSlots, Block, Pass.Panel);
            for (const auto& Mesh : Models.FindChecked(Draw.Mesh))
            {
                Mesh.Draw(Commands, Material.Primitive, Draw.Count);
            }
            Block += UniformSize;
        }
        Layer.Finish(Commands);
        Filter(Commands, Layer);
    }
}

TArray<FColor> FScene::Capture(FCommands& Commands, const FObject& Shot)
{
    int32 Width = Shot->GetIntegerField(TEXT("width"));
    int32 Height = Shot->GetIntegerField(TEXT("height"));
    const auto& Panels = Shot->GetArrayField(TEXT("panels"));
    TArray<FColor> Image;
    Image.Init(FColor::Black, Width * Height);
    for (int32 Index = 0; Index < FMath::Max(1, Panels.Num()); ++Index)
    {
        const auto& Layer = Targets.FindChecked(FName(TEXT("output"), Index + 1));
        int32 Left = Panels.IsEmpty() ? 0 : Panels[Index]->AsArray()[0]->AsNumber();
        int32 Top = Panels.IsEmpty() ? 0 : Panels[Index]->AsArray()[1]->AsNumber();
        TArray<FColor> Pixels;
        FReadSurfaceDataFlags Flags(RCM_MinMax);
        Flags.SetLinearToGamma(false);
        Commands.Transition(FRHITransitionInfo(Layer.Image, ERHIAccess::SRVGraphics, ERHIAccess::CopySrc));
        Commands.ReadSurfaceData(Layer.Image, FIntRect(FIntPoint::ZeroValue, Layer.Size), Pixels, Flags);
        Commands.Transition(FRHITransitionInfo(Layer.Image, ERHIAccess::CopySrc, ERHIAccess::SRVGraphics));
        for (int32 Row = 0; Row < Layer.Size.Y; ++Row)
        {
            auto* Dest = Image.GetData() + (Row + Top) * Width + Left;
            const auto* Src = Pixels.GetData() + (Layer.Size.Y - Row - 1) * Layer.Size.X;
            FMemory::Memcpy(Dest, Src, Layer.Size.X * sizeof(FColor));
        }
    }
    return Image;
}
}

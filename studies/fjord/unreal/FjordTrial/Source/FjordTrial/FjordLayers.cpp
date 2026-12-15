#include "FjordScene.h"
#include "RHIStaticStates.h"

namespace Fjord
{
static void SwitchLevel(FCommands& Commands, FRHITexture* Image, int32 Mip, ERHIAccess Before, ERHIAccess After)
{
    if (Image->GetNumMips() == 1)
    {
        Commands.Transition(FRHITransitionInfo(Image, Before, After));
        return;
    }
    const FRHITransitionInfo Change(Image, Before, After, EResourceTransitionFlags::None, Mip);
    const auto* Barrier = RHICreateTransition({ERHIPipeline::Graphics, ERHIPipeline::Graphics,
        ERHITransitionCreateFlags::None, MakeArrayView(&Change, 1)});
    Commands.BeginTransition(Barrier);
    Commands.EndTransition(Barrier);
}

void FLayer::Create(FCommands& Commands, FIntPoint Extent, bool WithDepth, int32 Samples, bool Mips)
{
    Size = Extent;
    int32 Levels = Mips ? FMath::FloorLog2(FMath::Max(Size.X, Size.Y)) + 1 : 1;
    Image = Commands.CreateTexture(FRHITextureCreateDesc::Create2D(TEXT("FjordColour"), Size, PF_R8G8B8A8)
        .SetFlags(TexCreate_RenderTargetable | TexCreate_ShaderResource)
        .SetNumMips(Levels).SetClearValue(FClearValueBinding::Transparent).SetInitialState(ERHIAccess::SRVGraphics));
    for (int32 Level = 0; Level < Levels - 1; ++Level)
    {
        Sources.Add(Commands.CreateShaderResourceView(Image, FRHIViewDesc::CreateTextureSRV()
            .SetDimension(ETextureDimension::Texture2D).SetMipRange(Level, 1)));
    }
    if (Samples > 1)
    {
        Multisample = Commands.CreateTexture(FRHITextureCreateDesc::Create2D(TEXT("FjordWings"), Size, PF_R8G8B8A8)
            .SetFlags(TexCreate_RenderTargetable).SetNumSamples(Samples)
            .SetClearValue(FClearValueBinding::Transparent).SetInitialState(ERHIAccess::RTV));
    }
    if (WithDepth)
    {
        Depth = Commands.CreateTexture(FRHITextureCreateDesc::Create2D(TEXT("FjordDepth"), Size, PF_DepthStencil)
            .SetFlags(TexCreate_DepthStencilTargetable).SetNumSamples(Samples)
            .SetClearValue(FClearValueBinding::DepthOne).SetInitialState(ERHIAccess::DSVWrite));
    }
}

void FLayer::Begin(FCommands& Commands)
{
    SwitchLevel(Commands, Image, 0, ERHIAccess::SRVGraphics, ERHIAccess::RTV);
    FRHITexture* Surface = Multisample ? Multisample.GetReference() : Image.GetReference();
    auto Store = Multisample ? ERenderTargetActions::Clear_Resolve : ERenderTargetActions::Clear_Store;
    FRHIRenderPassInfo Info(Surface, Store);
    if (Multisample)
    {
        Info.ColorRenderTargets[0].ResolveTarget = Image;
    }
    if (Depth)
    {
        Info.DepthStencilRenderTarget.DepthStencilTarget = Depth;
        Info.DepthStencilRenderTarget.Action = EDepthStencilTargetActions::ClearDepthStencil_DontStoreDepthStencil;
        Info.DepthStencilRenderTarget.ExclusiveDepthStencil = FExclusiveDepthStencil::DepthWrite_StencilWrite;
    }
    Commands.BeginRenderPass(Info, TEXT("FjordScene"));
    Commands.SetViewport(0, 0, 0, Size.X, Size.Y, 1);
}

void FLayer::Finish(FCommands& Commands)
{
    Commands.EndRenderPass();
    SwitchLevel(Commands, Image, 0, ERHIAccess::RTV, ERHIAccess::SRVGraphics);
}

static void Blit(FCommands& Commands, const FMaterial& Material, FRHITexture* Target,
    int32 Level, FRHITexture* Texture, FRHIShaderResourceView* View)
{
    FRHIRenderPassInfo Info(Target, ERenderTargetActions::DontLoad_Store, nullptr, Level);
    Commands.BeginRenderPass(Info, TEXT("FjordBlit"));
    const auto Extent = Target->GetMipDimensions(Level);
    Commands.SetViewport(0, 0, 0, Extent.X, Extent.Y, 1);
    Material.Bind(Commands, TEXT("Screen"), false);
    auto& Params = Commands.GetScratchShaderParameters();
    Params.SetShaderSampler(0, TStaticSamplerState<SF_Trilinear>::GetRHI());
    if (View)
        Params.SetShaderResourceViewParameter(1, View);
    else
        Params.SetShaderTexture(1, Texture);
    Commands.SetBatchedShaderParameters(Material.Pixel, Params);
    Commands.DrawPrimitive(0, 1, 1);
    Commands.EndRenderPass();
}

void FScene::Filter(FCommands& Commands, FLayer& Layer)
{
    for (int32 Index = 0; Index < Layer.Sources.Num(); ++Index)
    {
        SwitchLevel(Commands, Layer.Image, Index + 1, ERHIAccess::SRVGraphics, ERHIAccess::RTV);
        Blit(Commands, Materials.FindChecked(TEXT("reduce")), Layer.Image, Index + 1, nullptr, Layer.Sources[Index]);
        SwitchLevel(Commands, Layer.Image, Index + 1, ERHIAccess::RTV, ERHIAccess::SRVGraphics);
    }
}

void FScene::Display(FCommands& Commands, FRHITexture* Window)
{
    const auto& Layer = Targets.FindChecked(FName(TEXT("output"), 1));
    Commands.Transition(FRHITransitionInfo(Window, ERHIAccess::Unknown, ERHIAccess::RTV));
    Blit(Commands, Materials.FindChecked(TEXT("display")), Window, 0, Layer.Image, nullptr);
}

void FScene::Prepare(FCommands& Commands, const FObject& Meta)
{
    FLayer Placeholder;
    Placeholder.Create(Commands, FIntPoint(1, 1), false, 1, false);
    Placeholder.Begin(Commands);
    Placeholder.Finish(Commands);
    Pictures.Add(TEXT("uMirrors"), Placeholder.Image);
    Pictures.Add(TEXT("uPeaks"), Placeholder.Image);
    auto Volume = Commands.CreateTexture(FRHITextureCreateDesc::Create3D(TEXT("FjordCloud"), 96, 96, 96, PF_R8G8)
        .SetFlags(TexCreate_ShaderResource).SetInitialState(ERHIAccess::SRVGraphics));
    auto Air = Director.Request("picture", TEXT("uWeather"));
    check(Air.Length == 96 * 96 * 96 * 2);
    Commands.UpdateTexture3D(Volume, 0, FUpdateTextureRegion3D(0, 0, 0, 0, 0, 0, 96, 96, 96), 192, 192 * 96, Air.Data);
    Pictures.Add(TEXT("uWeather"), Volume);
    for (const auto& Picture : Meta->GetArrayField(TEXT("pictures")))
    {
        const auto& Plate = Picture->AsArray();
        const auto& Size = Plate[2]->AsArray();
        FIntPoint Extent(Size[0]->AsNumber(), Size[1]->AsNumber());
        FLayer Layer;
        Layer.Create(Commands, Extent, false, 1, true);
        auto Pixels = Director.Request("picture", Plate[0]->AsString());
        check(Pixels.Length == Extent.X * Extent.Y * 4);
        Commands.UpdateTexture2D(Layer.Image, 0, FUpdateTextureRegion2D(0, 0, 0, 0, Extent.X, Extent.Y),
            Extent.X * 4, Pixels.Data);
        SwitchLevel(Commands, Layer.Image, 0, ERHIAccess::RTV, ERHIAccess::SRVGraphics);
        Filter(Commands, Layer);
        Pictures.Add(FName(Plate[0]->AsString()), Layer.Image);
        Commands.ImmediateFlush(EImmediateFlushType::DispatchToRHIThread);
    }
}
}

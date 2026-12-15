#include "FjordScene.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "PipelineStateCache.h"
#include "RHIStaticStates.h"
#include "Serialization/MemoryWriter.h"
#include "ShaderCore.h"
#include "VulkanShaderResources.h"

namespace Fjord
{
static EVertexElementType Element(const FString& Format)
{
    if (Format == TEXT("Float32x3")) return VET_Float3;
    if (Format == TEXT("Float32x2")) return VET_Float2;
    if (Format == TEXT("Sint16x4")) return VET_Short4;
    if (Format == TEXT("Sint16x2")) return VET_Short2;
    check(Format == TEXT("Sint8x4") || Format == TEXT("Uint8x4") || Format == TEXT("Uint8x2"));
    return VET_UByte4;
}

static FShaderHash Compile(const FString& Stage, const FObject& Meta, int32 UniformSize,
    TArray<FName>& Slots, FShaderCode& Code)
{
    TArray<uint8> Module;
    verify(FFileHelper::LoadFileToArray(Module, *(FPaths::ProjectContentDir() / TEXT("Fjord") / (Stage + TEXT(".spv")))));
    FVulkanShaderHeader Header(FVulkanShaderHeader::EZero);
    Header.DebugName = Stage;
    Header.CodeHash = FShaderHash::HashBuffer(Module.GetData(), Module.Num());
    Header.SpirvCRC = uint32(Meta->GetNumberField(TEXT("crc")));
    Header.InOutMask = Meta->GetIntegerField(TEXT("mask"));
    for (const auto& Binding : Meta->GetArrayField(TEXT("bindings")))
    {
        const FString Key = Binding->AsString();
        Slots.Emplace(Key);
        auto& Info = Header.Bindings.AddDefaulted_GetRef();
        if (Key == TEXT("uniforms"))
        {
            check(Slots.Num() == 1);
            Info.DescriptorType = VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;
            Header.PackedGlobalsSize = UniformSize;
            Header.NumBoundUniformBuffers = 1;
            Header.UniformBufferInfos.AddZeroed();
        }
        else if (Key == TEXT("clamp") || Key == TEXT("repeat"))
        {
            Info.DescriptorType = VK_DESCRIPTOR_TYPE_SAMPLER;
        }
        else
        {
            Info.DescriptorType = VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
        }
    }
    FShaderResourceTable Table;
    FMemoryWriter Writer(Code.GetWriteAccess(), true);
    Writer << Header << Table << Module;
    Code.AddOptionalData(FShaderCodeName::Key, TCHAR_TO_ANSI(*Stage));
    return Header.CodeHash;
}

void FMaterial::Load(const FString& Name, const FObject& Program, const FObject& Formats, int32 UniformSize)
{
    FVertexDeclarationElementList Layout;
    if (Formats->HasField(Name))
    {
        for (const auto& Item : Formats->GetArrayField(Name))
        {
            const auto& Attr = Item->AsObject();
            Layout.Emplace(Attr->GetIntegerField(TEXT("binding")), Attr->GetIntegerField(TEXT("offset")),
                Element(Attr->GetStringField(TEXT("format"))), Attr->GetIntegerField(TEXT("location")),
                Attr->GetIntegerField(TEXT("stride")), Attr->GetBoolField(TEXT("instance")));
        }
    }
    Vertices = RHICreateVertexDeclaration(Layout);
    FShaderCode VS, PS;
    auto VertexHash = Compile(Name + TEXT(".vert"), Program->GetObjectField(TEXT("vert")), UniformSize, VertexSlots, VS);
    auto PixelHash = Compile(Name + TEXT(".frag"), Program->GetObjectField(TEXT("frag")), UniformSize, PixelSlots, PS);
    Vertex = RHICreateVertexShader(FRHICreateShaderDesc(VS.GetReadView()));
    Pixel = RHICreatePixelShader(FRHICreateShaderDesc(PS.GetReadView()));
    Vertex->SetHash(VertexHash);
    Pixel->SetHash(PixelHash);
    if (Name == TEXT("birds") || Name == TEXT("shadow") || Name == TEXT("canopy") ||
        Name == TEXT("torrent") || Name == TEXT("spray"))
    {
        Primitive = PT_TriangleStrip;
    }
}

static FRHIBlendState* Composite(FName Mode)
{
    if (Mode == TEXT("Depth")) return TStaticBlendState<CW_NONE>::GetRHI();
    if (Mode == TEXT("Shadow"))
        return TStaticBlendState<CW_RGBA, BO_Add, BF_One, BF_InverseSourceColor, BO_Add, BF_One, BF_InverseSourceAlpha>::GetRHI();
    if (Mode == TEXT("Torrent"))
        return TStaticBlendState<CW_RGBA, BO_Add, BF_SourceAlpha, BF_InverseSourceAlpha, BO_Add, BF_Zero, BF_One>::GetRHI();
    if (Mode == TEXT("Transparent") || Mode == TEXT("Over") || Mode == TEXT("Flat"))
        return TStaticBlendState<CW_RGBA, BO_Add, BF_One, BF_InverseSourceAlpha, BO_Add, BF_One, BF_InverseSourceAlpha>::GetRHI();
    return TStaticBlendState<>::GetRHI();
}

void FMaterial::Bind(FCommands& Commands, FName Mode, bool Depth) const
{
    FGraphicsPipelineStateInitializer State;
    Commands.ApplyCachedRenderTargets(State);
    State.BoundShaderState.VertexDeclarationRHI = Vertices;
    State.BoundShaderState.VertexShaderRHI = Vertex;
    State.BoundShaderState.PixelShaderRHI = Pixel;
    State.PrimitiveType = Primitive;
    State.RasterizerState = TStaticRasterizerState<>::GetRHI();
    State.BlendState = Composite(Mode);
    if (!Depth || Mode == TEXT("Screen"))
        State.DepthStencilState = TStaticDepthStencilState<false, CF_Always>::GetRHI();
    else if (Mode == TEXT("Transparent") || Mode == TEXT("Torrent"))
        State.DepthStencilState = TStaticDepthStencilState<false, CF_LessEqual>::GetRHI();
    else
        State.DepthStencilState = TStaticDepthStencilState<true, CF_LessEqual>::GetRHI();
    SetGraphicsPipelineState(Commands, State, 0);
}
}

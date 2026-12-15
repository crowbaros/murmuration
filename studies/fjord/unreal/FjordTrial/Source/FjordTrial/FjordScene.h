#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "RHICommandList.h"

namespace Fjord
{
using FObject = TSharedPtr<FJsonObject>;
using FCommands = FRHICommandListImmediate;

struct FReply
{
    const uint8* Data;
    int64 Length;
    const uint8* Uniforms;
    int64 UniformBytes;

    FString Text() const;
};

struct FObservation
{
    void* Display;
    void* Surface;
    const char* Folder;
    uint64 Frame;
    double World;
    uint32 Width;
    uint32 Height;
    uint32 Paths;
};

class FDirector
{
    using FCall = FReply (*)(const char*, const char*, int32, int32, double);
    void* Library = nullptr;
    FCall Call = nullptr;

public:
    using FObserve = bool (*)(const FObservation*);
    FObserve Observe = nullptr;
    FDirector();
    ~FDirector();
    FDirector(const FDirector&) = delete;
    FDirector& operator=(const FDirector&) = delete;
    FReply Request(const char* Method, const FString& Text = {}, int32 Group = 0, int32 Stream = 0, double At = 0) const;
};

FObject Parse(const FString& Text);
FString Encode(const FObject& Object);
FIntPoint Pair(const FObject& Object, const TCHAR* Key);

struct FMaterial
{
    FVertexDeclarationRHIRef Vertices;
    FVertexShaderRHIRef Vertex;
    FPixelShaderRHIRef Pixel;
    TArray<FName> VertexSlots;
    TArray<FName> PixelSlots;
    EPrimitiveType Primitive = PT_TriangleList;

    void Load(const FString& Name, const FObject& Program, const FObject& Formats, int32 UniformSize);
    void Bind(FCommands& Commands, FName Mode, bool Depth) const;
};

struct FMesh
{
    TArray<FBufferRHIRef> Streams;
    FBufferRHIRef Index;
    int32 Count;
    int32 Instances;
    int32 Vertices;

    void Draw(FCommands& Commands, EPrimitiveType Type, int32 Override) const;
};

struct FLayer
{
    FTextureRHIRef Image;
    FTextureRHIRef Multisample;
    FTextureRHIRef Depth;
    TArray<FShaderResourceViewRHIRef> Sources;
    FIntPoint Size;

    void Create(FCommands& Commands, FIntPoint Extent, bool WithDepth, int32 Samples, bool Mips);
    void Begin(FCommands& Commands);
    void Finish(FCommands& Commands);
};

struct FDraw
{
    FName Shader;
    FName Mesh;
    FName Mode;
    int32 Count;
};

struct FPass
{
    FName Name;
    FName Target;
    FIntPoint Size;
    bool Depth;
    bool Mips;
    int32 Samples;
    int32 Panel;
    TArray<FDraw> Draws;
};

struct FPlan
{
    TArray<FPass> Passes;
    int32 Draws = 0;
    int32 Paths = 0;
    FIntPoint Buffer;
    TArray<uint8> Description;

    void Read(const FReply& Reply, int32 UniformSize);
};

struct FScene
{
    FDirector Director;
    FPlan Plan;
    TMap<FName, FMaterial> Materials;
    TMap<FName, TArray<FMesh>> Models;
    TMap<FName, FTextureRHIRef> Pictures;
    TMap<FName, FLayer> Targets;
    int32 UniformSize = 0;
    FString Hash;
    TMap<FString, FString> Cues;
    TSet<TTuple<FName, FName, bool, int32>> Pipelines;

    void Open(FCommands& Commands, const FString& Pack, bool Live = false);
    const uint8* Sample(double At);
    void Paint(FCommands& Commands, const uint8* Block);
    void Display(FCommands& Commands, FRHITexture* Window);
    TArray<FColor> Capture(FCommands& Commands, const FObject& Shot);

private:
    void Prepare(FCommands& Commands, const FObject& Meta);
    void Filter(FCommands& Commands, FLayer& Layer);
    void Resize(FCommands& Commands);
    void Parameters(FCommands& Commands, FRHIGraphicsShader* Shader, const TArray<FName>& Slots,
        const uint8* Uniforms, int32 Panel);
};
}

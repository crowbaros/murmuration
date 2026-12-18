#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "LookoutViewport.generated.h"

UCLASS()
class ULookoutViewport final : public UGameViewportClient
{
    GENERATED_BODY()
public:
    virtual void Draw(FViewport* Viewport, FCanvas* Canvas) override;

private:
    int32 Frame = 0;
    int32 Count = 0;
    int32 Warmup = 48;
    int32 Steps = 1;
    struct FSample
    {
        double Time;
        FVector Eye;
        FVector Target;
        float Focal;
        float Focus;
        float Aperture;
        float Blink;
    };

    TSharedPtr<class FLookoutPlayback> Playback;
    TArray<FSample> Samples;
    FString Folder;
    bool bPrepared = false;
    bool bDone = false;

    UPROPERTY()
    TObjectPtr<class ACineCameraActor> Lens;
    UPROPERTY()
    TObjectPtr<class USkeletalMeshComponent> Bird;
    UPROPERTY()
    TObjectPtr<class UAnimSequence> Action;

    UPROPERTY()
    TObjectPtr<class UMaterialInstanceDynamic> Iris;
    UPROPERTY()
    TObjectPtr<class UMaterialInstanceDynamic> Water;
    UPROPERTY()
    TObjectPtr<class UMaterialInstanceDynamic> Clouds;

    void ReadSamples();
    bool Prepare();
    FSample Interpolate(double Time) const;
    void Compose(const FSample& Sample);
    void Finish();
    void Save(FViewport* Viewport, int32 Number);
};

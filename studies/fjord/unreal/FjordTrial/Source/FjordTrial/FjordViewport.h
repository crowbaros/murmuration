#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "FjordViewport.generated.h"

namespace Fjord
{
class FBatch;
struct FStream;
}

UCLASS(Transient)
class UFjordViewport final : public UGameViewportClient
{
    GENERATED_BODY()

public:
    virtual void Draw(FViewport* Viewport, FCanvas* SceneCanvas) override;
    virtual void BeginDestroy() override;
    virtual void CloseRequested(FViewport* Viewport) override;
    virtual bool InputKey(const FInputKeyEventArgs& EventArgs) override;

private:
    TSharedPtr<Fjord::FStream, ESPMode::ThreadSafe> Stream;
    TSharedPtr<Fjord::FBatch, ESPMode::ThreadSafe> Batch;
    uint64 LastRecordingFrame = MAX_uint64;
    bool bFinished = false;
    void Record();
    void Finish();
};

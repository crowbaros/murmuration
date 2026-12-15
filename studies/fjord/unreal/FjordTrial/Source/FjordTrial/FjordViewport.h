#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "FjordViewport.generated.h"

namespace Fjord
{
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
    bool bFinished = false;
    void Finish();
};

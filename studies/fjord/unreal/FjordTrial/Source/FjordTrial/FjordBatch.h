#pragma once

#include "FjordScene.h"

namespace Fjord
{
FObject Settings(const FObject& Job);

struct FTake;

class FBatch
{
    FString Pack;
    TArray<TSharedPtr<FJsonValue>> Jobs;
    int32 Index = 0;
    TUniquePtr<FScene> Scene;
    TUniquePtr<FTake> Take;

public:
    FBatch(const FString& Path, TArray<TSharedPtr<FJsonValue>>&& Requests);
    ~FBatch();
    bool Advance(FCommands& Commands);
    void Close(FCommands& Commands);
};
}

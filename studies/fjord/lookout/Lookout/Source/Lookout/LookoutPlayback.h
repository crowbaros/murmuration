#pragma once

#include "CoreMinimal.h"

class FLookoutPlayback final
{
public:
    FLookoutPlayback(const FString& Library, const FString& Folder, void* Window);
    FLookoutPlayback(const FLookoutPlayback&) = delete;
    FLookoutPlayback& operator=(const FLookoutPlayback&) = delete;
    ~FLookoutPlayback();

    double Time();
    bool Observe(FIntPoint Size, double Moment, double Duration, double Bearing, float Blink);

private:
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

    using FObserve = bool (*)(const FObservation*);
    void* Handle = nullptr;
    void* Display = nullptr;
    void* Surface = nullptr;
    FObserve Mark = nullptr;
    FString Target;
    uint64 Frame = 0;
    double Start = 0.;
    double PreRoll = 0.;
    double Left = 360.;
    double Right = -360.;
    int32 Closures = 0;
    bool Closed = false;
};

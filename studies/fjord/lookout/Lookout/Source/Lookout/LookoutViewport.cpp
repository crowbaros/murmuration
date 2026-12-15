#include "LookoutViewport.h"

#include "Animation/AnimSequence.h"
#include "Animation/SkeletalMeshActor.h"
#include "AssetCompilingManager.h"
#include "Camera/PlayerCameraManager.h"
#include "CineCameraActor.h"
#include "CineCameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "UnrealClient.h"

void ULookoutViewport::ReadSamples()
{
    TArray<FString> Rows;
    if (Count < 1 || Steps < 1 || Warmup < 6 ||
        !FFileHelper::LoadFileToStringArray(Rows, *(Folder / TEXT("exposure.txt"))) ||
        Rows.Num() != 1 + static_cast<int64>(Count - 1) * Steps)
        UE_LOG(LogTemp, Fatal, TEXT("Invalid Lookout interval"));
    for (const FString& Row : Rows)
    {
        TArray<FString> Parts;
        Row.ParseIntoArrayWS(Parts);
        if (Parts.Num() != 11) UE_LOG(LogTemp, Fatal, TEXT("Invalid Lookout camera row"));
        double Values[11];
        for (int32 I = 0; I < Parts.Num(); ++I)
            if (!LexTryParseString(Values[I], *Parts[I]) || !FMath::IsFinite(Values[I]))
                UE_LOG(LogTemp, Fatal, TEXT("Invalid Lookout camera value"));
        if (Values[0] < 0 || Values[0] > 12 || Values[7] <= 0 || Values[8] <= 0 || Values[9] <= 0 ||
            Values[10] < 0 || Values[10] > 1 || (!Samples.IsEmpty() && Values[0] <= Samples.Last().Time))
            UE_LOG(LogTemp, Fatal, TEXT("Lookout camera value outside the shot"));
        Samples.Add(FSample{Values[0], FVector(Values[1], Values[2], Values[3]),
            FVector(Values[4], Values[5], Values[6]), float(Values[7]), float(Values[8]),
            float(Values[9]), float(Values[10])});
    }
}

bool ULookoutViewport::Prepare()
{
    UWorld* Scene = GetWorld();
    if (!Scene || !Scene->HasBegunPlay() || !Scene->GetFirstPlayerController()) return false;
    const TCHAR* Params = FCommandLine::Get();
    if (!FParse::Value(Params, TEXT("LookoutOutput="), Folder))
    {
        bDone = true;
        return false;
    }
    FParse::Value(Params, TEXT("LookoutCount="), Count);
    FParse::Value(Params, TEXT("LookoutWarmup="), Warmup);
    FParse::Value(Params, TEXT("LookoutSteps="), Steps);
    ReadSamples();
    for (TActorIterator<ACineCameraActor> It(Scene); It; ++It)
        if (It->ActorHasTag(TEXT("Watch"))) Lens = *It;
    for (TActorIterator<ASkeletalMeshActor> It(Scene); It; ++It)
        if (It->ActorHasTag(TEXT("Perch"))) Bird = It->GetSkeletalMeshComponent();
    Action = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Vigil/Listen.Listen"));
    if (!Lens || !Bird || !Action || Action->GetPlayLength() < Samples.Last().Time)
        UE_LOG(LogTemp, Fatal, TEXT("The camera, bird and complete movement are required"));
    for (TActorIterator<AStaticMeshActor> It(Scene); It; ++It)
    {
        if (It->ActorHasTag(TEXT("Firth"))) Water = It->GetStaticMeshComponent()->CreateDynamicMaterialInstance(0);
        if (It->ActorHasTag(TEXT("Horizon"))) Clouds = It->GetStaticMeshComponent()->CreateDynamicMaterialInstance(0);
    }
    Iris = Bird->CreateDynamicMaterialInstance(Bird->GetMaterialIndex(TEXT("Eye")));
    if (!Iris || !Water || !Clouds) UE_LOG(LogTemp, Fatal, TEXT("Missing Lookout material"));
    Bird->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Bird->SetAnimation(Action);
    Bird->SetPlayRate(0);
    Bird->SetEnableGravity(false);
    Bird->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Bird->SetComponentTickEnabled(false);
    APlayerController* Controller = Scene->GetFirstPlayerController();
    if (APawn* Pawn = Controller->GetPawn())
    {
        Pawn->SetActorHiddenInGame(true);
        Pawn->SetActorEnableCollision(false);
    }
    Controller->bAutoManageActiveCameraTarget = false;
    Controller->SetViewTarget(Lens);
    FAssetCompilingManager::Get().FinishAllCompilation();
    FlushRenderingCommands();
    Frame = -Warmup;
    UCineCameraComponent* Camera = Lens->GetCineCameraComponent();
    UE_LOG(LogTemp, Display, TEXT("Lookout scene %s eye %s lens %.3f focus %.3f duration %.3f"),
        *Bird->Bounds.GetBox().ToString(), *Bird->GetSocketLocation(TEXT("Gaze")).ToString(),
        Camera->CurrentFocalLength, Camera->FocusSettings.ManualFocusDistance, Action->GetPlayLength());
    for (const TCHAR* Key : {TEXT("r.DynamicGlobalIlluminationMethod"), TEXT("r.Lumen.DiffuseIndirect.Allow"),
         TEXT("r.ReflectionMethod"), TEXT("r.Lumen.Reflections.Allow"), TEXT("r.Lumen.HardwareRayTracing"),
         TEXT("r.Shadow.Virtual.Enable"), TEXT("r.AntiAliasingMethod"), TEXT("r.ScreenPercentage"), TEXT("r.RayTracing")})
    {
        IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Key);
        if (Var) UE_LOG(LogTemp, Display, TEXT("Lookout %s %s"), Key, *Var->GetString());
    }
    return true;
}

void ULookoutViewport::Compose(const FSample& Sample)
{
    Lens->SetActorLocationAndRotation(Sample.Eye, (Sample.Target - Sample.Eye).Rotation());
    UCineCameraComponent* Camera = Lens->GetCineCameraComponent();
    Camera->SetCurrentFocalLength(Sample.Focal);
    Camera->SetCurrentAperture(Sample.Aperture);
    FCameraFocusSettings Focus = Camera->FocusSettings;
    Focus.ManualFocusDistance = Sample.Focus;
    Camera->SetFocusSettings(Focus);
    Iris->SetScalarParameterValue(TEXT("Blink"), Sample.Blink);
    Water->SetScalarParameterValue(TEXT("Elapsed"), Sample.Time);
    Clouds->SetScalarParameterValue(TEXT("Elapsed"), Sample.Time);
    Bird->SetPosition(Sample.Time, false);
    Bird->TickAnimation(0, false);
    Bird->RefreshBoneTransforms();
    Bird->UpdateComponentToWorld();
    Bird->MarkRenderDynamicDataDirty();
    if (APlayerCameraManager* View = GetWorld()->GetFirstPlayerController()->PlayerCameraManager)
        View->UpdateCamera(0);
}

void ULookoutViewport::Save(FViewport* Viewport, int32 Number)
{
    const FIntPoint Size = Viewport->GetSizeXY();
    TArray<FColor> Pixels;
    if (!GetViewportScreenShot(Viewport, Pixels) || Pixels.Num() != Size.X * Size.Y)
        UE_LOG(LogTemp, Fatal, TEXT("Lookout readback failed"));
    for (FColor& Pixel : Pixels) Pixel.A = 255;
    TArray64<uint8> File;
    FImageUtils::PNGCompressImageArray(Size.X, Size.Y, Pixels, File);
    const FString Path = Folder / FString::Printf(TEXT("%06d.png"), Number);
    if (File.IsEmpty() || !FFileHelper::SaveArrayToFile(File, *Path, &IFileManager::Get(), FILEWRITE_NoReplaceExisting))
        UE_LOG(LogTemp, Fatal, TEXT("Lookout could not write picture %d"), Number);
    if (Number % 30 == 0 || Number == Count - 1)
    {
        const UCineCameraComponent* Camera = Lens->GetCineCameraComponent();
        UE_LOG(LogTemp, Display, TEXT("Lookout frame %d %d x %d at %.6f, view %s lens %.4f focus %.4f gaze %s"),
            Number, Size.X, Size.Y, Samples[Number * Steps].Time, *Lens->GetActorLocation().ToString(),
            Camera->CurrentFocalLength, Camera->FocusSettings.ManualFocusDistance, *Bird->GetSocketRotation(TEXT("Gaze")).ToString());
    }
}

void ULookoutViewport::Draw(FViewport* Viewport, FCanvas* Canvas)
{
    if (!bPrepared && !bDone) bPrepared = Prepare();
    if (bPrepared && !bDone)
    {
        if (Frame == 1 - Warmup || Frame == -4)
        {
            FlushRenderingCommands();
            UE_LOG(LogTemp, Display, TEXT("Lookout waiting for %d assets"), FAssetCompilingManager::Get().GetNumRemainingAssets());
            FAssetCompilingManager::Get().FinishAllCompilation();
            FlushRenderingCommands();
        }
        Compose(Samples[FMath::Max(0, Frame)]);
    }
    Super::Draw(Viewport, Canvas);
    if (!bPrepared || bDone) return;
    if (Frame >= 0 && Frame % Steps == 0) Save(Viewport, Frame / Steps);
    if (++Frame == Samples.Num())
    {
        bDone = true;
        UE_LOG(LogTemp, Display, TEXT("Lookout complete %d"), Count);
        FPlatformMisc::RequestExit(false);
    }
}

#include "Modules/ModuleManager.h"
#include "Misc/CoreMisc.h"

class FLookoutModule final : public FDefaultGameModuleImpl
{
public:
    void StartupModule() override
    {
        if (IsRunningGame())
        {
            FModuleManager::Get().LoadModuleBinaryOnly(TEXT("CascadeRuntime"));
        }
    }
};

IMPLEMENT_PRIMARY_GAME_MODULE(FLookoutModule, Lookout, "Lookout");

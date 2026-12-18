#include "Modules/ModuleManager.h"
#include "Misc/App.h"

class FLookoutModule final : public FDefaultGameModuleImpl
{
public:
    void StartupModule() override
    {
        if (FApp::CanEverRender())
        {
            FModuleManager::Get().LoadModuleBinaryOnly(TEXT("CascadeRuntime"));
        }
    }
};

IMPLEMENT_PRIMARY_GAME_MODULE(FLookoutModule, Lookout, "Lookout");

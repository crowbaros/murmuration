using UnrealBuildTool;

public class Lookout : ModuleRules
{
    public Lookout(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "CinematicCamera", "ImageWrapper", "RenderCore", "RHI"
        });
        PrivateDependencyModuleNames.AddRange(new[] { "ApplicationCore", "Slate", "SlateCore" });
        AddEngineThirdPartyPrivateStaticDependencies(target, "SDL3");
    }
}

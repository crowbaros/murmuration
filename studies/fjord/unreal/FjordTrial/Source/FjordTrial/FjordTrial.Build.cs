using UnrealBuildTool;

public class FjordTrial : ModuleRules
{
    public FjordTrial(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "ApplicationCore", "InputCore", "Projects",
            "RenderCore", "RHI", "VulkanRHI", "Json", "Slate", "SlateCore"
        });
        AddEngineThirdPartyPrivateStaticDependencies(target, "Vulkan", "SDL3");
    }
}

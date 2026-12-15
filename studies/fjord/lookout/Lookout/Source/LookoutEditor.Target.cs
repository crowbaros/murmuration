using UnrealBuildTool;

public class LookoutEditorTarget : TargetRules
{
    public LookoutEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("Lookout");
    }
}

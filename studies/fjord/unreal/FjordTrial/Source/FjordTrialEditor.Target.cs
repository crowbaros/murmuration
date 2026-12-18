using UnrealBuildTool;

public class FjordTrialEditorTarget : TargetRules
{
    public FjordTrialEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("FjordTrial");
    }
}

using UnrealBuildTool;

public class FjordTrialTarget : TargetRules
{
    public FjordTrialTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        BuildEnvironment = TargetBuildEnvironment.Unique;
        GlobalDefinitions.Add("UE_TRACE_ALLOW_TCP_CONTROL=0");
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("FjordTrial");
    }
}

using UnrealBuildTool;
public class EvercoreHost : ModuleRules
{
    public EvercoreHost(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] {"Core","HTTP"});
    }
}

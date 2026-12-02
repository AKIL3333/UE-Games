using UnrealBuildTool;

public class __NAME__ : ModuleRules
{
	public __NAME__(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "ImageWrapper" });
		// Add as the game needs them: "ControlRig", "RigVM" (grips), "PhysicsControl" (hit reactions), "UMG", "Niagara".
	}
}

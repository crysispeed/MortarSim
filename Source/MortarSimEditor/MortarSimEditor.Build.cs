using UnrealBuildTool;

/** Editor-only tooling for the setup scripts. Never part of a packaged game. */
public class MortarSimEditor : ModuleRules
{
	public MortarSimEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"UMG"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"UMGEditor",
			"UnrealEd"
		});

		PublicIncludePaths.Add(ModuleDirectory);
	}
}

using UnrealBuildTool;

public class MortarSim : ModuleRules
{
	public MortarSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		// Modules whose types appear in our public headers.
		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"GameplayAbilities",
			"GameplayTags",
			"GameplayTasks",
			"UMG"
		});

		// Modules only used inside .cpp files.
		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Niagara",
			"Slate",
			"SlateCore"
		});

		// Lets us include headers by folder, e.g. #include "Stations/MortarPawn.h"
		PublicIncludePaths.Add(ModuleDirectory);
	}
}

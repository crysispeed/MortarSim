using UnrealBuildTool;
using System.Collections.Generic;

public class MortarSimEditorTarget : TargetRules
{
	public MortarSimEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V6;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_7;
		ExtraModuleNames.Add("MortarSim");
		ExtraModuleNames.Add("MortarSimEditor");
	}
}

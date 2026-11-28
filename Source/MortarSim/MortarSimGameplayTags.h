#pragma once

#include "NativeGameplayTags.h"

/**
 * Native gameplay tags used by the project.
 * Declaring them in C++ means a typo becomes a compile error instead of a silent invalid tag.
 */
namespace MortarSimGameplayTags
{
	// Ability tags: used to activate an ability without knowing its class.
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Mortar_Fire);
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Observer_MarkTarget);

	// Cooldown tags: granted by the cooldown Gameplay Effects (GE_MortarFireCooldown, GE_MarkTargetCooldown).
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(Cooldown_Mortar_Fire);
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(Cooldown_Observer_MarkTarget);

	// Gameplay Cue tags: cosmetic events the server's abilities trigger on every machine (GC_ assets in /Game/MortarSim/Cues).
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(GameplayCue_Mortar_Fire);
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(GameplayCue_Mortar_Impact);
	UE_DECLARE_GAMEPLAY_TAG_EXTERN(GameplayCue_Observer_MarkTarget);
}

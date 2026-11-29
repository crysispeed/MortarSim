#pragma once

#include "Abilities/GameplayAbility.h"
#include "CoreMinimal.h"
#include "MarkTargetAbility.generated.h"

/**
 * Marks the point the Forward Observer is looking at as the shared target. Runs on the server only.
 * Flow: trace from the observer's view (no hit = no cooldown) -> CommitAbility (cooldown) -> write into the GameState
 *       -> "target marked" cue (GC_Observer_MarkTarget) -> EndAbility.
 * Blueprint child GA_MarkTarget sets CooldownGameplayEffectClass.
 */
UCLASS(Abstract)
class MORTARSIM_API UMarkTargetAbility : public UGameplayAbility
{
	GENERATED_BODY()

public:
	UMarkTargetAbility();

	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo,
		const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
};

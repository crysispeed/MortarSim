#pragma once

#include "Abilities/GameplayAbility.h"
#include "CoreMinimal.h"
#include "MortarFireAbility.generated.h"

class AMortarPawn;
class AMortarProjectile;

/**
 * Fires one mortar shell. Runs on the server only.
 * Flow: CommitAbility (applies the cooldown GE) -> spawn projectile -> EndAbility.
 * Blueprint child GA_MortarFire sets ProjectileClass and CooldownGameplayEffectClass.
 */
UCLASS(Abstract)
class MORTARSIM_API UMortarFireAbility : public UGameplayAbility
{
	GENERATED_BODY()

public:
	UMortarFireAbility();

	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo,
		const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Mortar")
	TSubclassOf<AMortarProjectile> ProjectileClass;

private:
	void SpawnProjectile(AMortarPawn& Mortar) const;
};

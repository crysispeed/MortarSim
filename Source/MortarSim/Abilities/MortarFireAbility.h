#pragma once

#include "Abilities/GameplayAbility.h"
#include "CoreMinimal.h"
#include "MortarFireAbility.generated.h"

class AMortarPawn;
class AMortarProjectile;

/**
 * Fires one mortar shell. Runs on the server only.
 * Flow: validate -> CommitAbility (applies the cooldown GE) -> spawn projectile -> fire cue (GC_Mortar_Fire) -> EndAbility.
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
	/** Returns true if a shell was spawned. */
	bool SpawnProjectile(AMortarPawn& Mortar) const;

	/** Muzzle flash, shock wave and shot sound for everyone (GAS replicates the cue through the mortar's ASC). */
	void ExecuteFireCue(AMortarPawn& Mortar) const;
};

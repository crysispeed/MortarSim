#pragma once

#include "CoreMinimal.h"
#include "Effects/OneShotEffect.h"
#include "GameplayCueNotify_Static.h"
#include "GameplayCueNotify_OneShotEffects.generated.h"

/**
 * Gameplay Cue that plays a list of one-shot Niagara effects where the cue happens.
 * Static notify: no actor is spawned, the class default object runs it, so it is cheap.
 *
 * Make a Blueprint child per cue (e.g. GC_Mortar_Fire), set its Gameplay Cue Tag and fill Effects.
 * The ability passes the place in the cue parameters: Location = where, Normal = which way the effects face.
 */
UCLASS(Abstract, Blueprintable)
class MORTARSIM_API UGameplayCueNotify_OneShotEffects : public UGameplayCueNotify_Static
{
	GENERATED_BODY()

public:
	virtual bool OnExecute_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) const override;

protected:
	/** Played at Parameters.Location, facing Parameters.Normal (e.g. two muzzle flashes and a shock wave in front). */
	UPROPERTY(EditDefaultsOnly, Category = "Effects")
	TArray<FOneShotEffect> Effects;
};

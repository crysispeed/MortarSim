#pragma once

#include "CoreMinimal.h"
#include "Effects/OneShotEffect.h"
#include "GameplayCueNotify_Static.h"
#include "GameplayCueNotify_OneShotEffects.generated.h"

class USoundAttenuation;
class USoundBase;

/**
 * Gameplay Cue that plays one-shot Niagara effects and a sound where the cue happens.
 * Static notify: no actor is spawned, the class default object runs it, so it is cheap.
 *
 * Make a Blueprint child per cue (e.g. GC_Mortar_Fire), set its Gameplay Cue Tag, fill Effects and/or Sounds.
 * The code that executes the cue passes the place in the cue parameters:
 * Location = where, Normal = which way the effects face.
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

	/** One of these plays each time, picked at random (e.g. two explosion variations). Leave empty for no sound. */
	UPROPERTY(EditDefaultsOnly, Category = "Sound")
	TArray<TObjectPtr<USoundBase>> Sounds;

	/** 2D: same volume everywhere, no position (UI-like feedback). 3D: plays at Location with SoundAttenuation. */
	UPROPERTY(EditDefaultsOnly, Category = "Sound")
	bool bPlaySoundIn2D = false;

	/** How the 3D sound fades with distance. Empty = the sound asset's own attenuation. */
	UPROPERTY(EditDefaultsOnly, Category = "Sound", meta = (EditCondition = "!bPlaySoundIn2D"))
	TObjectPtr<USoundAttenuation> SoundAttenuation;

private:
	void PlaySound(const UObject* WorldContextObject, const FVector& Location) const;
};

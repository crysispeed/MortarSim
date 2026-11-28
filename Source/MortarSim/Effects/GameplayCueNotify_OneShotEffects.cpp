#include "Effects/GameplayCueNotify_OneShotEffects.h"

#include "GameFramework/Actor.h"

bool UGameplayCueNotify_OneShotEffects::OnExecute_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) const
{
	// Runs on every machine the cue reaches. OneShotEffect::Play skips a dedicated server (no screen).
	const FRotator Facing = FVector(Parameters.Normal).Rotation();
	for (const FOneShotEffect& Effect : Effects)
	{
		OneShotEffect::Play(MyTarget, Effect, Parameters.Location, Facing);
	}
	return true;
}

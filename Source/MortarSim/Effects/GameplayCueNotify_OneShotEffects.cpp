#include "Effects/GameplayCueNotify_OneShotEffects.h"

#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

bool UGameplayCueNotify_OneShotEffects::OnExecute_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) const
{
	// Runs on every machine the cue reaches. OneShotEffect::Play skips a dedicated server (no screen).
	const FRotator Facing = FVector(Parameters.Normal).Rotation();
	for (const FOneShotEffect& Effect : Effects)
	{
		OneShotEffect::Play(MyTarget, Effect, Parameters.Location, Facing);
	}
	PlaySound(MyTarget, Parameters.Location);
	return true;
}

void UGameplayCueNotify_OneShotEffects::PlaySound(const UObject* WorldContextObject, const FVector& Location) const
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	if (Sounds.IsEmpty() || !World || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	USoundBase* Sound = Sounds[FMath::RandRange(0, Sounds.Num() - 1)];
	if (!Sound)
	{
		return;
	}

	if (bPlaySoundIn2D)
	{
		UGameplayStatics::PlaySound2D(WorldContextObject, Sound);
	}
	else
	{
		UGameplayStatics::PlaySoundAtLocation(WorldContextObject, Sound, Location, FRotator::ZeroRotator,
			/*VolumeMultiplier*/ 1.0f, /*PitchMultiplier*/ 1.0f, /*StartTime*/ 0.0f, SoundAttenuation);
	}
}

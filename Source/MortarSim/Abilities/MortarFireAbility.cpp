#include "Abilities/MortarFireAbility.h"

#include "Engine/World.h"
#include "MortarSimGameplayTags.h"
#include "Projectiles/MortarProjectile.h"
#include "Stations/MortarPawn.h"

UMortarFireAbility::UMortarFireAbility()
{
	// One ability object per mortar, reused for every shot.
	InstancingPolicy = EGameplayAbilityInstancingPolicy::InstancedPerActor;

	// Spawning a replicated actor cannot be predicted on the client, so the server does all the work.
	NetExecutionPolicy = EGameplayAbilityNetExecutionPolicy::ServerOnly;

	// The mortar activates abilities by tag, so it never needs to know this class.
	SetAssetTags(FGameplayTagContainer(MortarSimGameplayTags::Ability_Mortar_Fire));
}

void UMortarFireAbility::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo,
	const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	// CommitAbility applies the cooldown GE. It returns false while still on cooldown: end as cancelled and stop.
	if (!CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ true);
		return;
	}

	AMortarPawn* Mortar = Cast<AMortarPawn>(GetAvatarActorFromActorInfo());
	if (IsValid(Mortar) && ProjectileClass)
	{
		SpawnProjectile(*Mortar);
	}

	EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ false);
}

void UMortarFireAbility::SpawnProjectile(AMortarPawn& Mortar) const
{
	const FVector LaunchVelocity = Mortar.GetLaunchVelocity();
	const FTransform SpawnTransform(LaunchVelocity.Rotation(), Mortar.GetMuzzleLocation());

	// Deferred spawn: lets us set the velocity before the projectile's BeginPlay runs.
	// Owner + Instigator = the mortar (the projectile ignores its owner when moving).
	AMortarProjectile* Projectile = GetWorld()->SpawnActorDeferred<AMortarProjectile>(ProjectileClass, SpawnTransform,
		&Mortar, &Mortar, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);

	if (Projectile)
	{
		Projectile->InitLaunchVelocity(LaunchVelocity);
		Projectile->FinishSpawning(SpawnTransform);
	}
}

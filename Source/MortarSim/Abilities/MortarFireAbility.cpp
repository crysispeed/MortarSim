#include "Abilities/MortarFireAbility.h"

#include "AbilitySystemComponent.h"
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
	// Check what we need first, so a misconfigured ability does not start the cooldown for nothing.
	AMortarPawn* Mortar = Cast<AMortarPawn>(GetAvatarActorFromActorInfo());
	if (!IsValid(Mortar) || !ProjectileClass)
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ true);
		return;
	}

	// CommitAbility applies the cooldown GE. It returns false while still on cooldown: end as cancelled and stop.
	if (!CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ true);
		return;
	}

	// The cue only plays if the shot really happened (cooldown passed above, shell spawned).
	if (SpawnProjectile(*Mortar))
	{
		ExecuteFireCue(*Mortar);
	}

	EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ false);
}

bool UMortarFireAbility::SpawnProjectile(AMortarPawn& Mortar) const
{
	const FVector LaunchVelocity = Mortar.GetLaunchVelocity();
	const FTransform SpawnTransform(LaunchVelocity.Rotation(), Mortar.GetMuzzleLocation());

	// Deferred spawn: lets us set the velocity before the projectile's BeginPlay runs.
	// Owner + Instigator = the mortar (the projectile ignores its owner when moving).
	AMortarProjectile* Projectile = GetWorld()->SpawnActorDeferred<AMortarProjectile>(ProjectileClass, SpawnTransform,
		&Mortar, &Mortar, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);

	if (!Projectile)
	{
		return false;
	}

	Projectile->InitLaunchVelocity(LaunchVelocity);
	Projectile->FinishSpawning(SpawnTransform);
	return true;
}

void UMortarFireAbility::ExecuteFireCue(AMortarPawn& Mortar) const
{
	// Where and which way: the muzzle, along the barrel. GC_Mortar_Fire does the visuals and the sound.
	FGameplayCueParameters CueParameters;
	CueParameters.Location = Mortar.GetMuzzleLocation();
	CueParameters.Normal = Mortar.GetLaunchVelocity().GetSafeNormal();
	CueParameters.Instigator = &Mortar;
	CueParameters.SourceObject = &Mortar;
	GetAbilitySystemComponentFromActorInfo()->ExecuteGameplayCue(MortarSimGameplayTags::GameplayCue_Mortar_Fire, CueParameters);
}

#include "Abilities/MarkTargetAbility.h"

#include "AbilitySystemComponent.h"
#include "Core/MortarSimGameState.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "MortarSim.h"
#include "MortarSimGameplayTags.h"
#include "Stations/ForwardObserverPawn.h"

UMarkTargetAbility::UMarkTargetAbility()
{
	InstancingPolicy = EGameplayAbilityInstancingPolicy::InstancedPerActor;

	// The server does the trace itself, so a client cannot mark a point it is not actually looking at.
	NetExecutionPolicy = EGameplayAbilityNetExecutionPolicy::ServerOnly;

	SetAssetTags(FGameplayTagContainer(MortarSimGameplayTags::Ability_Observer_MarkTarget));
}

void UMarkTargetAbility::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo,
	const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	if (!CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ true);
		return;
	}

	const AForwardObserverPawn* Observer = Cast<AForwardObserverPawn>(GetAvatarActorFromActorInfo());
	AMortarSimGameState* GameState = GetWorld()->GetGameState<AMortarSimGameState>();

	FHitResult Hit;
	if (!IsValid(Observer) || !IsValid(GameState))
	{
		UE_LOG(LogMortarSim, Warning, TEXT("%s: needs a ForwardObserverPawn avatar and an AMortarSimGameState."), *GetName());
	}
	else if (Observer->TraceView(Hit))
	{
		GameState->Auth_SetMarkedTarget(Hit.ImpactPoint, Hit.Distance);

		// "Target marked" sound for both players (GC_Observer_MarkTarget plays it in 2D).
		FGameplayCueParameters CueParameters;
		CueParameters.Location = Hit.ImpactPoint;
		GetAbilitySystemComponentFromActorInfo()->ExecuteGameplayCue(MortarSimGameplayTags::GameplayCue_Observer_MarkTarget, CueParameters);
		UE_LOG(LogMortarSim, Log, TEXT("Target marked at %s, %.0f m from the observer (hit %s)."),
			*Hit.ImpactPoint.ToString(), Hit.Distance / 100.0f, *GetNameSafe(Hit.GetActor()));
	}
	else
	{
		const FVector Direction = (Hit.TraceEnd - Hit.TraceStart).GetSafeNormal();
		UE_LOG(LogMortarSim, Log, TEXT("Mark target: nothing under the crosshair within range. Trace from %s, direction %s (pitch %.1f), length %.0f m."),
			*Hit.TraceStart.ToString(), *Direction.ToString(), Direction.Rotation().Pitch, FVector::Dist(Hit.TraceStart, Hit.TraceEnd) / 100.0f);
#if ENABLE_DRAW_DEBUG
		// Visible in the server's window (the listen-server host) for 10 s.
		DrawDebugLine(GetWorld(), Hit.TraceStart, Hit.TraceEnd, FColor::Red, false, 10.0f, 0, 3.0f);
#endif
	}

	EndAbility(Handle, ActorInfo, ActivationInfo, /*bReplicateEndAbility*/ true, /*bWasCancelled*/ false);
}

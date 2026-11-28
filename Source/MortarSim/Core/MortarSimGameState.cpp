#include "Core/MortarSimGameState.h"

#include "Net/UnrealNetwork.h"

void AMortarSimGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AMortarSimGameState, MarkedTarget);
}

void AMortarSimGameState::Auth_SetMarkedTarget(const FVector& TargetLocation, float DistanceFromObserver)
{
	check(HasAuthority());

	MarkedTarget.Location = TargetLocation;
	MarkedTarget.DistanceFromObserver = DistanceFromObserver;
	MarkedTarget.bIsSet = true;

	// OnRep only runs on clients. Call it here so the listen-server host (and server-side listeners) update too.
	OnRep_MarkedTarget();
}

void AMortarSimGameState::Auth_ClearMarkedTarget()
{
	check(HasAuthority());

	// A default FMarkedTargetInfo has bIsSet = false, which every listener already treats as "no target".
	MarkedTarget = FMarkedTargetInfo();
	OnRep_MarkedTarget();
}

void AMortarSimGameState::OnRep_MarkedTarget()
{
	OnMarkedTargetChanged.Broadcast(MarkedTarget);
}

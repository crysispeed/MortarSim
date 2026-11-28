#include "Core/MortarSimGameState.h"

#include "Engine/World.h"
#include "MortarSim.h"
#include "Net/UnrealNetwork.h"
#include "Targeting/TargetMarker.h"

void AMortarSimGameState::BeginPlay()
{
	Super::BeginPlay();

	// The marker is a purely local visual: the target data already replicates once, through MarkedTarget.
	// A dedicated server has no screen, so it never needs one.
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	if (!TargetMarkerClass)
	{
		UE_LOG(LogMortarSim, Warning, TEXT("%s: TargetMarkerClass is not set, the marked target will not be visible."), *GetName());
		return;
	}

	GetWorld()->SpawnActor<ATargetMarker>(TargetMarkerClass);
}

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

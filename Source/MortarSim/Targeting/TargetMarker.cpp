#include "Targeting/TargetMarker.h"

#include "Components/StaticMeshComponent.h"
#include "Core/MortarSimGameState.h"
#include "Engine/World.h"
#include "MortarSim.h"

ATargetMarker::ATargetMarker()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false;

#if WITH_EDITORONLY_DATA
	// World Partition: the target can be anywhere, so the marker must stay loaded wherever the players are.
	bIsSpatiallyLoaded = false;
#endif

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	RootComponent = SceneRoot;

	MarkerMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MarkerMesh"));
	MarkerMesh->SetupAttachment(SceneRoot);
	MarkerMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MarkerMesh->SetGenerateOverlapEvents(false);
	MarkerMesh->SetCastShadow(false);
}

void ATargetMarker::BeginPlay()
{
	Super::BeginPlay();

	AMortarSimGameState* GameState = GetWorld()->GetGameState<AMortarSimGameState>();
	if (!IsValid(GameState))
	{
		UE_LOG(LogMortarSim, Warning, TEXT("%s: no AMortarSimGameState found, the marker will never move."), *GetName());
		SetActorHiddenInGame(true);
		return;
	}

	GameState->OnMarkedTargetChanged.AddDynamic(this, &ATargetMarker::HandleMarkedTargetChanged);

	// A target may already be marked (e.g. late join).
	HandleMarkedTargetChanged(GameState->GetMarkedTarget());
}

void ATargetMarker::HandleMarkedTargetChanged(const FMarkedTargetInfo& TargetInfo)
{
	SetActorHiddenInGame(!TargetInfo.bIsSet);

	if (TargetInfo.bIsSet)
	{
		SetActorLocation(TargetInfo.Location);
		UE_LOG(LogMortarSim, Verbose, TEXT("%s moved to %s."), *GetName(), *TargetInfo.Location.ToString());
	}
}

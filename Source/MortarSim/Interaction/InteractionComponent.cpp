#include "Interaction/InteractionComponent.h"

#include "GameFramework/Pawn.h"
#include "Interaction/Interactable.h"

UInteractionComponent::UInteractionComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	// Needed so the component can send its own Server RPC.
	SetIsReplicatedByDefault(true);
}

void UInteractionComponent::BeginPlay()
{
	Super::BeginPlay();

	if (AActor* Owner = GetOwner())
	{
		Owner->OnActorBeginOverlap.AddDynamic(this, &UInteractionComponent::HandleOwnerBeginOverlap);
		Owner->OnActorEndOverlap.AddDynamic(this, &UInteractionComponent::HandleOwnerEndOverlap);
	}
}

void UInteractionComponent::HandleOwnerBeginOverlap(AActor* OverlappedActor, AActor* OtherActor)
{
	if (IsValid(OtherActor) && OtherActor->Implements<UInteractable>())
	{
		SetFocusedActor(OtherActor);
	}
}

void UInteractionComponent::HandleOwnerEndOverlap(AActor* OverlappedActor, AActor* OtherActor)
{
	if (OtherActor == FocusedActor.Get())
	{
		SetFocusedActor(nullptr);
	}
}

void UInteractionComponent::SetFocusedActor(AActor* NewFocusedActor)
{
	FocusedActor = NewFocusedActor;
	OnFocusedInteractableChanged.Broadcast(NewFocusedActor);
}

void UInteractionComponent::TryInteract()
{
	if (AActor* Target = FocusedActor.Get())
	{
		ServerInteract(Target);
	}
}

void UInteractionComponent::ServerInteract_Implementation(AActor* TargetActor)
{
	APawn* OwnerPawn = GetOwner<APawn>();
	IInteractable* Interactable = Cast<IInteractable>(TargetActor);
	if (!IsValid(OwnerPawn) || !Interactable)
	{
		return;
	}

	if (FVector::Dist(OwnerPawn->GetActorLocation(), TargetActor->GetActorLocation()) > MaxInteractionDistance)
	{
		return;
	}

	if (!Interactable->CanInteract(OwnerPawn))
	{
		return;
	}

	Interactable->Interact(OwnerPawn);
}

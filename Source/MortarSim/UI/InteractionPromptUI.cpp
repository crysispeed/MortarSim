#include "UI/InteractionPromptUI.h"

#include "Components/TextBlock.h"
#include "GameFramework/Pawn.h"
#include "Interaction/Interactable.h"
#include "Interaction/InteractionComponent.h"

void UInteractionPromptUI::NativeConstruct()
{
	Super::NativeConstruct();

	if (const APawn* OwningPawn = GetOwningPlayerPawn())
	{
		InteractionComponent = OwningPawn->FindComponentByClass<UInteractionComponent>();
	}

	if (UInteractionComponent* Interaction = InteractionComponent.Get())
	{
		Interaction->OnFocusedInteractableChanged.AddDynamic(this, &UInteractionPromptUI::HandleFocusedInteractableChanged);
		HandleFocusedInteractableChanged(Interaction->GetFocusedActor());
	}
	else
	{
		HandleFocusedInteractableChanged(nullptr);
	}
}

void UInteractionPromptUI::NativeDestruct()
{
	StopListeningToFocusedActor();

	if (UInteractionComponent* Interaction = InteractionComponent.Get())
	{
		Interaction->OnFocusedInteractableChanged.RemoveDynamic(this, &UInteractionPromptUI::HandleFocusedInteractableChanged);
	}

	Super::NativeDestruct();
}

void UInteractionPromptUI::HandleFocusedInteractableChanged(AActor* NewFocusedActor)
{
	StopListeningToFocusedActor();
	FocusedActor = NewFocusedActor;

	if (IInteractable* Interactable = Cast<IInteractable>(NewFocusedActor))
	{
		PromptChangedHandle = Interactable->OnInteractionPromptChanged().AddUObject(this, &UInteractionPromptUI::RefreshPrompt);
	}

	RefreshPrompt();
}

void UInteractionPromptUI::RefreshPrompt()
{
	const IInteractable* Interactable = Cast<IInteractable>(FocusedActor.Get());
	if (!Interactable)
	{
		PromptText->SetVisibility(ESlateVisibility::Collapsed);
		return;
	}

	PromptText->SetText(Interactable->GetInteractionPrompt());
	PromptText->SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UInteractionPromptUI::StopListeningToFocusedActor()
{
	if (IInteractable* Interactable = Cast<IInteractable>(FocusedActor.Get()))
	{
		Interactable->OnInteractionPromptChanged().Remove(PromptChangedHandle);
	}
	PromptChangedHandle.Reset();
}

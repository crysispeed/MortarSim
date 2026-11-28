#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "InteractionPromptUI.generated.h"

class UInteractionComponent;
class UTextBlock;

/** On-foot screen: shows "Press F to operate ..." while the character is next to a station. */
UCLASS(Abstract)
class MORTARSIM_API UInteractionPromptUI : public UUserWidget
{
	GENERATED_BODY()

protected:
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> PromptText;

private:
	UFUNCTION()
	void HandleFocusedInteractableChanged(AActor* NewFocusedActor);

	/** Shows the focused actor's current prompt, or hides the text if nothing is in range. */
	void RefreshPrompt();

	/** Stops listening to the focused actor's prompt changes. */
	void StopListeningToFocusedActor();

	TWeakObjectPtr<UInteractionComponent> InteractionComponent;

	/** The station in range. Its prompt can change while we stand next to it ("in use" -> "Press F"). */
	TWeakObjectPtr<AActor> FocusedActor;
	FDelegateHandle PromptChangedHandle;
};

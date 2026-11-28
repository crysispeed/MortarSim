#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "Interactable.generated.h"

class APawn;

// C++-only interface (cannot be implemented in Blueprint), so a plain Cast<IInteractable> is safe.
UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UInteractable : public UInterface
{
	GENERATED_BODY()
};

/**
 * Anything the character can use with the F key.
 * The character only knows this interface, never the concrete station classes (Dependency Inversion).
 */
class MORTARSIM_API IInteractable
{
	GENERATED_BODY()

public:
	/** Can this pawn use me right now? (e.g. false if another player is already using the station) */
	virtual bool CanInteract(const APawn* InteractingPawn) const = 0;

	/** Server only. Performs the interaction. */
	virtual void Interact(APawn* InteractingPawn) = 0;

	/** Text shown on screen while the character is in range. */
	virtual FText GetInteractionPrompt() const = 0;

	/** Fires on every machine when GetInteractionPrompt() changes (e.g. the station became free), so the UI can refresh. */
	virtual FSimpleMulticastDelegate& OnInteractionPromptChanged() = 0;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "MortarSimPlayerController.generated.h"

class UInputMappingContext;

/**
 * The player's persistent "brain". It survives pawn swaps (Character <-> Mortar <-> Observer).
 * Owns the active Input Mapping Context so only the current pawn's keys are active.
 */
UCLASS()
class MORTARSIM_API AMortarSimPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	/** Replaces all active mapping contexts with the given one. Called by a pawn when we start controlling it. */
	void SetPawnMappingContext(const UInputMappingContext* MappingContext);

protected:
	/** Called on the server when the player disconnects. */
	virtual void PawnLeavingGame() override;
};

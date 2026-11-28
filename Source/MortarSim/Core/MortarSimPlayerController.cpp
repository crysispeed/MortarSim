#include "Core/MortarSimPlayerController.h"

#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "InputMappingContext.h"
#include "Stations/StationPawn.h"

void AMortarSimPlayerController::SetPawnMappingContext(const UInputMappingContext* MappingContext)
{
	if (!IsLocalController())
	{
		return;
	}

	UEnhancedInputLocalPlayerSubsystem* InputSubsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
	if (!InputSubsystem)
	{
		return;
	}

	// Each pawn brings its own complete set of keys (e.g. Space = Jump on foot, Space = Fire on the mortar),
	// so we clear everything and add only the new pawn's context.
	InputSubsystem->ClearAllMappings();
	if (MappingContext)
	{
		InputSubsystem->AddMappingContext(MappingContext, 0);
	}
}

void AMortarSimPlayerController::PawnLeavingGame()
{
	// The default behaviour destroys the controlled pawn. If the player leaves while operating a station,
	// that would destroy the station itself. So we first hand control back to the player's character.
	if (AStationPawn* Station = GetPawn<AStationPawn>())
	{
		Station->Auth_ReleaseOperator();
	}

	// Now GetPawn() is the character, which is the correct thing to destroy.
	Super::PawnLeavingGame();
}

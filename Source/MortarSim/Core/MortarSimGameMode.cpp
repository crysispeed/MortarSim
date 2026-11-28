#include "Core/MortarSimGameMode.h"

#include "Core/MortarSimGameState.h"
#include "Core/MortarSimHUD.h"
#include "Core/MortarSimPlayerController.h"

AMortarSimGameMode::AMortarSimGameMode()
{
	GameStateClass = AMortarSimGameState::StaticClass();
	PlayerControllerClass = AMortarSimPlayerController::StaticClass();
	HUDClass = AMortarSimHUD::StaticClass();
}

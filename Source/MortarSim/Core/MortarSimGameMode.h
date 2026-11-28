#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MortarSimGameMode.generated.h"

/**
 * Server-only rules of the match. Here it only picks the framework classes.
 * The Blueprint child (BP_MortarSimGameMode) sets DefaultPawnClass and HUDClass to the BP versions.
 */
UCLASS()
class MORTARSIM_API AMortarSimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AMortarSimGameMode();
};

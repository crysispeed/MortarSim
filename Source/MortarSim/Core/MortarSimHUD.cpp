#include "Core/MortarSimHUD.h"

#include "Blueprint/UserWidget.h"
#include "GameFramework/PlayerController.h"

void AMortarSimHUD::BeginPlay()
{
	Super::BeginPlay();

	APlayerController* PlayerController = GetOwningPlayerController();
	if (!IsValid(PlayerController))
	{
		return;
	}

	// Fires on the server and on clients whenever the controller gets a new pawn.
	PlayerController->OnPossessedPawnChanged.AddDynamic(this, &AMortarSimHUD::HandlePossessedPawnChanged);

	// The pawn may already be possessed before the HUD exists.
	ShowWidgetForPawn(PlayerController->GetPawn());
}

void AMortarSimHUD::HandlePossessedPawnChanged(APawn* OldPawn, APawn* NewPawn)
{
	ShowWidgetForPawn(NewPawn);
}

void AMortarSimHUD::ShowWidgetForPawn(APawn* Pawn)
{
	if (IsValid(ActiveWidget))
	{
		ActiveWidget->RemoveFromParent();
		ActiveWidget = nullptr;
	}

	const FPawnWidgetConfig* Config = FindConfigForPawn(Pawn);
	if (!Config)
	{
		ApplyInputMode(false);
		return;
	}

	if (Config->WidgetClass)
	{
		ActiveWidget = CreateWidget<UUserWidget>(GetOwningPlayerController(), Config->WidgetClass);
		ActiveWidget->AddToViewport();
	}

	ApplyInputMode(Config->bShowMouseCursor);
}

const FPawnWidgetConfig* AMortarSimHUD::FindConfigForPawn(const APawn* Pawn) const
{
	if (!IsValid(Pawn))
	{
		return nullptr;
	}

	for (const FPawnWidgetConfig& Config : PawnWidgets)
	{
		if (Config.PawnClass && Pawn->IsA(Config.PawnClass))
		{
			return &Config;
		}
	}
	return nullptr;
}

void AMortarSimHUD::ApplyInputMode(bool bShowMouseCursor)
{
	APlayerController* PlayerController = GetOwningPlayerController();
	if (!IsValid(PlayerController))
	{
		return;
	}

	PlayerController->SetShowMouseCursor(bShowMouseCursor);

	if (bShowMouseCursor)
	{
		// Keyboard still drives the game (arrows, Space), the mouse can click the UI.
		FInputModeGameAndUI InputMode;
		InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		InputMode.SetHideCursorDuringCapture(false);
		PlayerController->SetInputMode(InputMode);
	}
	else
	{
		PlayerController->SetInputMode(FInputModeGameOnly());
	}
}

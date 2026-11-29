#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "MortarSimHUD.generated.h"

class UTargetIndicatorUI;
class UUserWidget;

/** Which widget to show while the player controls a given pawn class. */
USTRUCT(BlueprintType)
struct FPawnWidgetConfig
{
	GENERATED_BODY()

	/** Pawn class this entry applies to (child classes match too). */
	UPROPERTY(EditAnywhere, Category = "UI")
	TSubclassOf<APawn> PawnClass;

	/** Widget created while controlling that pawn. */
	UPROPERTY(EditAnywhere, Category = "UI")
	TSubclassOf<UUserWidget> WidgetClass;

	/** True for UIs that need the mouse (e.g. the Mortar UI with slider and button). */
	UPROPERTY(EditAnywhere, Category = "UI")
	bool bShowMouseCursor = false;
};

/**
 * Client-only UI owner. Swaps the on-screen widget every time the player possesses a different pawn.
 * Adding a new pawn type only needs a new entry in PawnWidgets, no code change.
 * The target indicator is shown on top of every screen, so it is created once and never swapped.
 */
UCLASS()
class MORTARSIM_API AMortarSimHUD : public AHUD
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;

	/** Removes this HUD's widgets and unbinds from the controller (a new HUD may replace this one). */
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Pawn class -> widget table. Filled in BP_MortarSimHUD. */
	UPROPERTY(EditDefaultsOnly, Category = "UI")
	TArray<FPawnWidgetConfig> PawnWidgets;

	/** On-screen marker over the marked target, visible on every screen. Set to WBP_TargetIndicator. */
	UPROPERTY(EditDefaultsOnly, Category = "UI")
	TSubclassOf<UTargetIndicatorUI> TargetIndicatorClass;

private:
	UFUNCTION()
	void HandlePossessedPawnChanged(APawn* OldPawn, APawn* NewPawn);

	void ShowWidgetForPawn(APawn* Pawn);
	const FPawnWidgetConfig* FindConfigForPawn(const APawn* Pawn) const;
	void ApplyInputMode(bool bShowMouseCursor);

	UPROPERTY(Transient)
	TObjectPtr<UUserWidget> ActiveWidget;

	UPROPERTY(Transient)
	TObjectPtr<UTargetIndicatorUI> TargetIndicatorWidget;
};

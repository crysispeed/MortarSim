#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "TargetIndicatorUI.generated.h"

class AMortarSimGameState;
class UTextBlock;
class UWidget;
struct FMarkedTargetInfo;

/**
 * On-screen marker over the marked target, shown on every screen (on foot, mortar, observer).
 * The beam in the world gets tiny far away; this marker stays readable at any range.
 * When the target is out of view, the marker waits at the screen edge with an arrow pointing to it.
 *
 * The HUD creates it once and keeps it on screen. Layout lives in WBP_TargetIndicator.
 */
UCLASS(Abstract)
class MORTARSIM_API UTargetIndicatorUI : public UUserWidget
{
	GENERATED_BODY()

protected:
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	/** The marker has to follow the camera, so it updates every frame. It does nothing while no target is marked. */
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	/**
	 * The marker itself (icon + text). Anchor it at the top-left of the canvas with alignment 0.5/0.5:
	 * the code moves it with a render translation.
	 */
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UWidget> TargetIndicator;

	/** Distance from the player's view, with "<" or ">" when the target is off the side of the screen. */
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> TargetIndicatorText;

	/** How close to the screen edge the marker may go when the target is out of view (UI units). */
	UPROPERTY(EditDefaultsOnly, Category = "Target Indicator")
	float EdgeMargin = 60.0f;

private:
	UFUNCTION()
	void HandleTargetChanged(const FMarkedTargetInfo& TargetInfo);

	/** Places the marker over the target, or at the nearest screen edge when the target is out of view. */
	void UpdateIndicator();

	bool bHasTarget = false;
	FVector TargetLocation = FVector::ZeroVector;

	TWeakObjectPtr<AMortarSimGameState> GameState;
};

#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "MortarUI.generated.h"

class AMortarPawn;
class AMortarSimGameState;
class UButton;
class USlider;
class USpinBox;
class UTextBlock;
struct FMarkedTargetInfo;
struct FMortarFireSolution;

/**
 * Mortar operator screen: muzzle speed input, 45-90 pitch slider, Fire button,
 * and the target data sent by the Forward Observer.
 * Layout lives in WBP_MortarUI. Widget names there must match the BindWidget names below.
 */
UCLASS(Abstract)
class MORTARSIM_API UMortarUI : public UUserWidget
{
	GENERATED_BODY()

protected:
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	/** Muzzle speed in m/s. */
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<USpinBox> LaunchSpeedSpinBox;

	/** Pitch in degrees (45-90). Set "Is Focusable" OFF in the designer so arrow keys keep turning the mortar. */
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<USlider> PitchSlider;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> PitchValueText;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> YawValueText;

	/** Set "Is Focusable" OFF in the designer, otherwise Space would also "click" the focused button. */
	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UButton> FireButton;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> TargetCoordinatesText;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> TargetDistanceText;

private:
	/** Every change while dragging or typing: the barrel and the trajectory follow live. */
	UFUNCTION()
	void HandleSpeedChanged(float NewSpeedInMetersPerSecond);

	/** Drag released or Enter pressed: the speed change is finished. */
	UFUNCTION()
	void HandleSpeedCommitted(float NewSpeedInMetersPerSecond, ETextCommit::Type CommitMethod);

	UFUNCTION()
	void HandlePitchChanged(float NewPitch);

	/** The slider was let go: the pitch change is finished. */
	UFUNCTION()
	void HandlePitchCommitted();

	UFUNCTION()
	void HandleFireClicked();

	UFUNCTION()
	void HandleFireSolutionChanged(const FMortarFireSolution& FireSolution);

	UFUNCTION()
	void HandleTargetChanged(const FMarkedTargetInfo& TargetInfo);

	TWeakObjectPtr<AMortarPawn> MortarPawn;
	TWeakObjectPtr<AMortarSimGameState> GameState;
};

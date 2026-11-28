#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "ForwardObserverUI.generated.h"

class AForwardObserverPawn;
class AMortarSimGameState;
class UTextBlock;
struct FMarkedTargetInfo;

/**
 * Observer screen (looking through the spotting camera): scope mask + crosshair (pure layout in WBP_ForwardObserverUI),
 * live coordinates/distance of the point under the crosshair, zoom, and the last marked target.
 */
UCLASS(Abstract)
class MORTARSIM_API UForwardObserverUI : public UUserWidget
{
	GENERATED_BODY()

protected:
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> LookAtCoordinatesText;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> LookAtDistanceText;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> ZoomText;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UTextBlock> MarkedTargetText;

private:
	UFUNCTION()
	void HandleLookAtUpdated(bool bHasHit, FVector LookAtLocation, float Distance);

	UFUNCTION()
	void HandleZoomChanged(float FieldOfView);

	UFUNCTION()
	void HandleMarkedTargetChanged(const FMarkedTargetInfo& TargetInfo);

	TWeakObjectPtr<AForwardObserverPawn> ObserverPawn;
	TWeakObjectPtr<AMortarSimGameState> GameState;
};

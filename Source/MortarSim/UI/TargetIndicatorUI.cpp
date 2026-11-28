#include "UI/TargetIndicatorUI.h"

#include "Blueprint/WidgetLayoutLibrary.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/TextBlock.h"
#include "Core/MortarSimGameState.h"
#include "GameFramework/PlayerController.h"
#include "UI/MortarSimUIFormat.h"

#define LOCTEXT_NAMESPACE "TargetIndicatorUI"

void UTargetIndicatorUI::NativeConstruct()
{
	Super::NativeConstruct();

	GameState = GetWorld()->GetGameState<AMortarSimGameState>();
	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.AddDynamic(this, &UTargetIndicatorUI::HandleTargetChanged);
		HandleTargetChanged(State->GetMarkedTarget());
	}
	else
	{
		TargetIndicator->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UTargetIndicatorUI::NativeDestruct()
{
	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.RemoveDynamic(this, &UTargetIndicatorUI::HandleTargetChanged);
	}

	Super::NativeDestruct();
}

void UTargetIndicatorUI::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (bHasTarget)
	{
		UpdateIndicator();
	}
}

void UTargetIndicatorUI::HandleTargetChanged(const FMarkedTargetInfo& TargetInfo)
{
	bHasTarget = TargetInfo.bIsSet;
	TargetLocation = TargetInfo.Location;

	if (bHasTarget)
	{
		UpdateIndicator();
	}
	else
	{
		TargetIndicator->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UTargetIndicatorUI::UpdateIndicator()
{
	const APlayerController* PlayerController = GetOwningPlayer();
	const APlayerCameraManager* Camera = PlayerController ? PlayerController->PlayerCameraManager.Get() : nullptr;
	if (!Camera)
	{
		return;
	}

	// Screen size in widget units (the root canvas fills the viewport).
	const FVector2D ScreenSize = UWidgetLayoutLibrary::GetViewportSize(this) / UWidgetLayoutLibrary::GetViewportScale(this);

	// Position is the marker's pivot (its alignment point). Keep the whole box on screen, not just the pivot:
	// the box reaches Alignment * Size to the left/top of the pivot and the rest to the right/bottom.
	// The size is last frame's layout, which is fine for a marker that moves smoothly.
	const UCanvasPanelSlot* CanvasSlot = Cast<UCanvasPanelSlot>(TargetIndicator->Slot);
	const FVector2D Alignment = CanvasSlot ? CanvasSlot->GetAlignment() : FVector2D(0.5f, 0.5f);
	const FVector2D Size = TargetIndicator->GetDesiredSize();
	const FVector2D Margin(EdgeMargin, EdgeMargin);
	const FVector2D MinPosition = Margin + Alignment * Size;
	const FVector2D MaxPosition = ScreenSize - Margin - (FVector2D(1.0f, 1.0f) - Alignment) * Size;

	FVector2D Position;
	const bool bInFrontOfCamera = UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(
		PlayerController, TargetLocation, Position, /*bPlayerViewportRelative*/ false);
	if (!bInFrontOfCamera)
	{
		// Behind the camera the projection means nothing: put the marker on the side the target is on.
		const FVector ToTarget = TargetLocation - Camera->GetCameraLocation();
		const bool bTargetOnRight = FVector::DotProduct(ToTarget, Camera->GetCameraRotation().Quaternion().GetRightVector()) >= 0.0f;
		Position = FVector2D(bTargetOnRight ? MaxPosition.X : MinPosition.X, ScreenSize.Y * 0.5f);
	}
	Position.X = FMath::Clamp(Position.X, MinPosition.X, MaxPosition.X);
	Position.Y = FMath::Clamp(Position.Y, MinPosition.Y, MaxPosition.Y);

	const FText Distance = MortarSimUIFormat::DistanceInMeters(FVector::Dist(Camera->GetCameraLocation(), TargetLocation));
	TargetIndicatorText->SetText(FText::Format(LOCTEXT("Label", "TARGET {0}"), Distance));
	// A render translation moves the widget without a new layout pass.
	TargetIndicator->SetRenderTranslation(Position);
	TargetIndicator->SetVisibility(ESlateVisibility::HitTestInvisible);
}

#undef LOCTEXT_NAMESPACE

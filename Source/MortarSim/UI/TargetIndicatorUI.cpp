#include "UI/TargetIndicatorUI.h"

#include "Blueprint/WidgetLayoutLibrary.h"
#include "Camera/PlayerCameraManager.h"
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
	const FVector2D MinPosition(EdgeMargin, EdgeMargin);
	const FVector2D MaxPosition = ScreenSize - MinPosition;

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
	FText Label = FText::Format(LOCTEXT("Label", "TARGET {0}"), Distance);

	// Off the side of the screen: an arrow tells the player which way to turn.
	if (Position.X <= MinPosition.X)
	{
		Label = FText::Format(LOCTEXT("LabelLeft", "< TARGET {0}"), Distance);
	}
	else if (Position.X >= MaxPosition.X)
	{
		Label = FText::Format(LOCTEXT("LabelRight", "TARGET {0} >"), Distance);
	}

	TargetIndicatorText->SetText(Label);
	// A render translation moves the widget without a new layout pass.
	TargetIndicator->SetRenderTranslation(Position);
	TargetIndicator->SetVisibility(ESlateVisibility::HitTestInvisible);
}

#undef LOCTEXT_NAMESPACE

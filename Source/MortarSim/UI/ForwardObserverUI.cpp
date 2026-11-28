#include "UI/ForwardObserverUI.h"

#include "Components/TextBlock.h"
#include "Core/MortarSimGameState.h"
#include "Stations/ForwardObserverPawn.h"
#include "UI/MortarSimUIFormat.h"

#define LOCTEXT_NAMESPACE "ForwardObserverUI"

void UForwardObserverUI::NativeConstruct()
{
	Super::NativeConstruct();

	ObserverPawn = Cast<AForwardObserverPawn>(GetOwningPlayerPawn());
	GameState = GetWorld()->GetGameState<AMortarSimGameState>();

	if (AForwardObserverPawn* Observer = ObserverPawn.Get())
	{
		Observer->OnLookAtUpdated.AddDynamic(this, &UForwardObserverUI::HandleLookAtUpdated);
		Observer->OnZoomChanged.AddDynamic(this, &UForwardObserverUI::HandleZoomChanged);
		HandleZoomChanged(Observer->GetFieldOfView());
	}

	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.AddDynamic(this, &UForwardObserverUI::HandleMarkedTargetChanged);
		HandleMarkedTargetChanged(State->GetMarkedTarget());
	}

	HandleLookAtUpdated(false, FVector::ZeroVector, 0.0f);
}

void UForwardObserverUI::NativeDestruct()
{
	if (AForwardObserverPawn* Observer = ObserverPawn.Get())
	{
		Observer->OnLookAtUpdated.RemoveDynamic(this, &UForwardObserverUI::HandleLookAtUpdated);
		Observer->OnZoomChanged.RemoveDynamic(this, &UForwardObserverUI::HandleZoomChanged);
	}
	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.RemoveDynamic(this, &UForwardObserverUI::HandleMarkedTargetChanged);
	}

	Super::NativeDestruct();
}

void UForwardObserverUI::HandleLookAtUpdated(bool bHasHit, FVector LookAtLocation, float Distance)
{
	if (!bHasHit)
	{
		LookAtCoordinatesText->SetText(LOCTEXT("OutOfRange", "Out of range"));
		LookAtDistanceText->SetText(FText::GetEmpty());
		return;
	}

	LookAtCoordinatesText->SetText(MortarSimUIFormat::LocationInMeters(LookAtLocation));
	LookAtDistanceText->SetText(FText::Format(LOCTEXT("Distance", "Distance: {0}"), MortarSimUIFormat::DistanceInMeters(Distance)));
}

void UForwardObserverUI::HandleZoomChanged(float FieldOfView)
{
	ZoomText->SetText(FText::Format(LOCTEXT("Zoom", "FOV: {0} deg  (wheel or Q / E)"), MortarSimUIFormat::Number(FieldOfView)));
}

void UForwardObserverUI::HandleMarkedTargetChanged(const FMarkedTargetInfo& TargetInfo)
{
	if (!TargetInfo.bIsSet)
	{
		MarkedTargetText->SetText(LOCTEXT("NoMark", "Press L to mark a target"));
		return;
	}

	MarkedTargetText->SetText(FText::Format(LOCTEXT("Marked", "Marked: {0}   (C: clear)"), MortarSimUIFormat::LocationInMeters(TargetInfo.Location)));
}

#undef LOCTEXT_NAMESPACE

#include "UI/MortarUI.h"

#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Components/Button.h"
#include "Components/Slider.h"
#include "Components/SpinBox.h"
#include "Components/TextBlock.h"
#include "Core/MortarSimGameState.h"
#include "Stations/MortarPawn.h"
#include "UI/MortarSimUIFormat.h"

#define LOCTEXT_NAMESPACE "MortarUI"

using MortarSimUIFormat::CentimetersPerMeter;

void UMortarUI::NativeConstruct()
{
	Super::NativeConstruct();

	MortarPawn = Cast<AMortarPawn>(GetOwningPlayerPawn());
	GameState = GetWorld()->GetGameState<AMortarSimGameState>();

	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		// Input ranges come from the pawn, so the limits live in one place.
		LaunchSpeedSpinBox->SetMinValue(Mortar->GetMinLaunchSpeed() / CentimetersPerMeter);
		LaunchSpeedSpinBox->SetMaxValue(Mortar->GetMaxLaunchSpeed() / CentimetersPerMeter);
		LaunchSpeedSpinBox->SetMinSliderValue(Mortar->GetMinLaunchSpeed() / CentimetersPerMeter);
		LaunchSpeedSpinBox->SetMaxSliderValue(Mortar->GetMaxLaunchSpeed() / CentimetersPerMeter);
		PitchSlider->SetMinValue(Mortar->GetMinPitch());
		PitchSlider->SetMaxValue(Mortar->GetMaxPitch());

		Mortar->OnFireSolutionChanged.AddDynamic(this, &UMortarUI::HandleFireSolutionChanged);
		HandleFireSolutionChanged(Mortar->GetFireSolution());
	}

	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.AddDynamic(this, &UMortarUI::HandleTargetChanged);
		HandleTargetChanged(State->GetMarkedTarget());
	}

	LaunchSpeedSpinBox->OnValueChanged.AddDynamic(this, &UMortarUI::HandleSpeedChanged);
	LaunchSpeedSpinBox->OnValueCommitted.AddDynamic(this, &UMortarUI::HandleSpeedCommitted);
	PitchSlider->OnValueChanged.AddDynamic(this, &UMortarUI::HandlePitchChanged);
	PitchSlider->OnMouseCaptureEnd.AddDynamic(this, &UMortarUI::HandlePitchCommitted);
	FireButton->OnClicked.AddDynamic(this, &UMortarUI::HandleFireClicked);
}

void UMortarUI::NativeDestruct()
{
	// The pawn and GameState live longer than this widget, so unbind to avoid calls into a dead widget.
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->OnFireSolutionChanged.RemoveDynamic(this, &UMortarUI::HandleFireSolutionChanged);
	}
	if (AMortarSimGameState* State = GameState.Get())
	{
		State->OnMarkedTargetChanged.RemoveDynamic(this, &UMortarUI::HandleTargetChanged);
	}

	Super::NativeDestruct();
}

void UMortarUI::HandleSpeedChanged(float NewSpeedInMetersPerSecond)
{
	// Same as the pitch slider: apply while dragging (local preview + unreliable stream to the server),
	// and send the final value reliably once the change is committed (HandleSpeedCommitted).
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->SetLaunchSpeed(NewSpeedInMetersPerSecond * CentimetersPerMeter);
	}
}

void UMortarUI::HandleSpeedCommitted(float NewSpeedInMetersPerSecond, ETextCommit::Type CommitMethod)
{
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->SetLaunchSpeed(NewSpeedInMetersPerSecond * CentimetersPerMeter);
		Mortar->CommitFireSolution();
	}

	// Give the keyboard back to the game, so Space fires instead of typing into the box.
	UWidgetBlueprintLibrary::SetFocusToGameViewport();
}

void UMortarUI::HandlePitchChanged(float NewPitch)
{
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->SetLaunchPitch(NewPitch);
	}
}

void UMortarUI::HandlePitchCommitted()
{
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->CommitFireSolution();
	}
}

void UMortarUI::HandleFireClicked()
{
	if (AMortarPawn* Mortar = MortarPawn.Get())
	{
		Mortar->RequestFire();
	}
}

void UMortarUI::HandleFireSolutionChanged(const FMortarFireSolution& FireSolution)
{
	PitchValueText->SetText(FText::Format(LOCTEXT("Pitch", "Pitch: {0} deg"), MortarSimUIFormat::Number(FireSolution.Pitch)));
	YawValueText->SetText(FText::Format(LOCTEXT("Yaw", "Yaw: {0} deg"), MortarSimUIFormat::Number(FireSolution.YawOffset)));

	// Keep the controls in sync with the real (clamped) values.
	PitchSlider->SetValue(FireSolution.Pitch);
	LaunchSpeedSpinBox->SetValue(FireSolution.LaunchSpeed / CentimetersPerMeter);
}

void UMortarUI::HandleTargetChanged(const FMarkedTargetInfo& TargetInfo)
{
	const AMortarPawn* Mortar = MortarPawn.Get();
	if (!TargetInfo.bIsSet || !Mortar)
	{
		TargetCoordinatesText->SetText(LOCTEXT("NoTarget", "Target: waiting for observer"));
		TargetDistanceText->SetText(FText::GetEmpty());
		return;
	}

	// The operator needs the distance from the mortar; the observer's distance is shown for reference.
	const float DistanceFromMortar = FVector::Dist(Mortar->GetActorLocation(), TargetInfo.Location);

	TargetCoordinatesText->SetText(MortarSimUIFormat::LocationInMeters(TargetInfo.Location));
	TargetDistanceText->SetText(FText::Format(LOCTEXT("TargetDistance", "Distance: {0}  (observer: {1})"),
		MortarSimUIFormat::DistanceInMeters(DistanceFromMortar),
		MortarSimUIFormat::DistanceInMeters(TargetInfo.DistanceFromObserver)));
}

#undef LOCTEXT_NAMESPACE

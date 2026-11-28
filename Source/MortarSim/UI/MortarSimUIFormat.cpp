#include "UI/MortarSimUIFormat.h"

#define LOCTEXT_NAMESPACE "MortarSimUIFormat"

namespace MortarSimUIFormat
{
	FText Number(float Value)
	{
		FNumberFormattingOptions Options;
		Options.MinimumFractionalDigits = 1;
		Options.MaximumFractionalDigits = 1;
		return FText::AsNumber(Value, &Options);
	}

	FText DistanceInMeters(float DistanceInCm)
	{
		return FText::Format(LOCTEXT("Meters", "{0} m"), Number(DistanceInCm / CentimetersPerMeter));
	}

	FText LocationInMeters(const FVector& LocationInCm)
	{
		return FText::Format(LOCTEXT("Location", "X: {0} m   Y: {1} m   Z: {2} m"),
			Number(LocationInCm.X / CentimetersPerMeter),
			Number(LocationInCm.Y / CentimetersPerMeter),
			Number(LocationInCm.Z / CentimetersPerMeter));
	}
}

#undef LOCTEXT_NAMESPACE

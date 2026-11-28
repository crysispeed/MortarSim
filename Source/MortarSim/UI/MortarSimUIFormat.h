#pragma once

#include "CoreMinimal.h"

/** Small text helpers shared by the widgets. Unreal units are centimeters, the UI shows meters. */
namespace MortarSimUIFormat
{
	inline constexpr float CentimetersPerMeter = 100.0f;

	/** "X: 12.3 m  Y: -4.0 m  Z: 1.5 m" */
	FText LocationInMeters(const FVector& LocationInCm);

	/** "123.4 m" */
	FText DistanceInMeters(float DistanceInCm);

	/** "12.3" (one decimal) */
	FText Number(float Value);
}

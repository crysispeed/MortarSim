#pragma once

#include "CoreMinimal.h"
#include "OneShotEffect.generated.h"

class UNiagaraSystem;

/**
 * Settings for a Niagara effect that plays once at a point: the mortar's muzzle flash, the shell's explosion.
 * Visual only: play it on every machine that has a screen (OneShotEffect::Play skips a dedicated server).
 */
USTRUCT(BlueprintType)
struct FOneShotEffect
{
	GENERATED_BODY()

	/** Niagara system to play. Nothing plays if empty. */
	UPROPERTY(EditAnywhere, Category = "Effect")
	TObjectPtr<UNiagaraSystem> System;

	/** Uniform scale. Scales the effect's transform and the size user parameters listed in SizeParameters. */
	UPROPERTY(EditAnywhere, Category = "Effect", meta = (ClampMin = "0.1"))
	float Scale = 1.0f;

	/**
	 * User parameters (without "User.") that hold a size and ignore the transform, e.g. EXP_Size.
	 * Each is set to its default value x Scale. Float, Vector2 and Vector3 parameters are supported.
	 */
	UPROPERTY(EditAnywhere, Category = "Effect")
	TArray<FName> SizeParameters;

	/**
	 * Stops emitting after this many seconds, so a looping system plays once (particles alive still finish).
	 * 0 = let the system end by itself.
	 */
	UPROPERTY(EditAnywhere, Category = "Effect", meta = (ClampMin = "0.0"))
	float Duration = 1.0f;

	/** Moves the effect this far (cm) along its facing direction, e.g. a shock wave in front of the muzzle. */
	UPROPERTY(EditAnywhere, Category = "Effect")
	float ForwardOffset = 0.0f;
};

namespace OneShotEffect
{
	/**
	 * Spawns the effect at Location, facing Rotation. Not attached to anything, so it outlives whoever played it.
	 * Does nothing on a dedicated server or without a system. Returns true if an effect was spawned.
	 */
	bool Play(const UObject* WorldContextObject, const FOneShotEffect& Effect, const FVector& Location, const FRotator& Rotation);
}

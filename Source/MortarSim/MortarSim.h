#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"

/** Main log category of the project. Use this instead of LogTemp. */
DECLARE_LOG_CATEGORY_EXTERN(LogMortarSim, Log, All);

namespace MortarSimCollision
{
	/**
	 * The "Projectile" object channel (DefaultEngine.ini, GameTraceChannel1). Tracing on it hits exactly what a shell
	 * hits: everything that blocks projectiles, but not other shells (the Projectile profile ignores its own channel).
	 */
	inline constexpr ECollisionChannel Projectile = ECC_GameTraceChannel1;
}

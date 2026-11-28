#include "Effects/OneShotEffect.h"

#include "Engine/World.h"
#include "MortarSim.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "TimerManager.h"

namespace
{
	/** Sets the effect's size user parameters to their defaults x Effect.Scale (sprite sizes ignore the transform). */
	void ScaleSizes(UNiagaraComponent* Component, const FOneShotEffect& Effect)
	{
		// The system's exposed (user) parameters hold the defaults the effect was authored with.
		const FNiagaraUserRedirectionParameterStore& Defaults = Effect.System->GetExposedParameters();

		for (const FName& ParameterName : Effect.SizeParameters)
		{
			const FName UserName(*(TEXT("User.") + ParameterName.ToString()));

			const FNiagaraVariable FloatParameter(FNiagaraTypeDefinition::GetFloatDef(), UserName);
			const FNiagaraVariable Vector2Parameter(FNiagaraTypeDefinition::GetVec2Def(), UserName);
			const FNiagaraVariable Vector3Parameter(FNiagaraTypeDefinition::GetVec3Def(), UserName);

			if (Defaults.IndexOf(FloatParameter) != INDEX_NONE)
			{
				Component->SetVariableFloat(ParameterName, Defaults.GetParameterValue<float>(FloatParameter) * Effect.Scale);
			}
			else if (Defaults.IndexOf(Vector2Parameter) != INDEX_NONE)
			{
				const FVector2f Size = Defaults.GetParameterValue<FVector2f>(Vector2Parameter);
				Component->SetVariableVec2(ParameterName, FVector2D(Size) * Effect.Scale);
			}
			else if (Defaults.IndexOf(Vector3Parameter) != INDEX_NONE)
			{
				const FVector3f Size = Defaults.GetParameterValue<FVector3f>(Vector3Parameter);
				Component->SetVariableVec3(ParameterName, FVector(Size) * Effect.Scale);
			}
			else
			{
				UE_LOG(LogMortarSim, Warning, TEXT("%s has no float/vector user parameter '%s' to scale."),
					*GetNameSafe(Effect.System), *ParameterName.ToString());
			}
		}
	}
}

bool OneShotEffect::Play(const UObject* WorldContextObject, const FOneShotEffect& Effect, const FVector& Location, const FRotator& Rotation)
{
	UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;

	// Visuals only: a dedicated server has no screen.
	if (!World || !Effect.System || World->GetNetMode() == NM_DedicatedServer)
	{
		return false;
	}

	const FVector EffectLocation = Location + Rotation.Vector() * Effect.ForwardOffset;

	// Auto-destroys once it has finished.
	UNiagaraComponent* Component = UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, Effect.System, EffectLocation,
		Rotation, FVector(Effect.Scale), /*bAutoDestroy*/ true);
	if (!Component)
	{
		return false;
	}

	ScaleSizes(Component, Effect);

	// Stop emitting after Duration, so a looping system plays only once. The timer lives on the world and is
	// bound weakly to the effect, so it still fires after whoever played it is gone.
	if (Effect.Duration > 0.0f)
	{
		FTimerHandle StopHandle;
		World->GetTimerManager().SetTimer(StopHandle,
			FTimerDelegate::CreateWeakLambda(Component, [Component]() { Component->Deactivate(); }),
			Effect.Duration, /*bLoop*/ false);
	}
	return true;
}

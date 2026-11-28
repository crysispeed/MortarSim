#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/GameStateBase.h"
#include "MortarSimGameState.generated.h"

/** The target the Forward Observer marked. Shared with every player through the GameState. */
USTRUCT(BlueprintType)
struct FMarkedTargetInfo
{
	GENERATED_BODY()

	/** World location of the marked point (cm). NetQuantize = rounded to 1 cm, smaller packets. */
	UPROPERTY(BlueprintReadOnly, Category = "Target")
	FVector_NetQuantize Location = FVector::ZeroVector;

	/** Distance from the observer's view camera to the target (cm). */
	UPROPERTY(BlueprintReadOnly, Category = "Target")
	float DistanceFromObserver = 0.0f;

	/** False until the observer marks a target for the first time. */
	UPROPERTY(BlueprintReadOnly, Category = "Target")
	bool bIsSet = false;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnMarkedTargetChangedSignature, const FMarkedTargetInfo&, TargetInfo);

/**
 * Public match state, replicated to all players.
 * Single source of truth for the marked target: the observer writes it (on the server); everything that shows it
 * (marker beam, on-screen target marker, Mortar and Observer UIs) reads it through OnMarkedTargetChanged.
 * Data only: it never creates anything visual.
 */
UCLASS()
class MORTARSIM_API AMortarSimGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server only. Stores a new marked target and notifies every listener. */
	void Auth_SetMarkedTarget(const FVector& TargetLocation, float DistanceFromObserver);

	/** Server only. Removes the marked target; every listener hides it (marker beam, on-screen marker, UI text). */
	void Auth_ClearMarkedTarget();

	const FMarkedTargetInfo& GetMarkedTarget() const { return MarkedTarget; }

	/** Fires on every machine (server and clients) when the marked target changes. */
	UPROPERTY(BlueprintAssignable, Category = "Target")
	FOnMarkedTargetChangedSignature OnMarkedTargetChanged;

private:
	UPROPERTY(ReplicatedUsing = OnRep_MarkedTarget)
	FMarkedTargetInfo MarkedTarget;

	/** Runs on clients when MarkedTarget arrives. The server must call it manually. */
	UFUNCTION()
	void OnRep_MarkedTarget();
};

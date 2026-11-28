#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "InteractionComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnFocusedInteractableChangedSignature, AActor*, FocusedActor);

/**
 * Lets its owner (the character) find and use IInteractable actors.
 * Detection uses overlap events (no Tick). The actual interaction runs on the server.
 */
UCLASS(ClassGroup = (MortarSim), meta = (BlueprintSpawnableComponent))
class MORTARSIM_API UInteractionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UInteractionComponent();

	/** Called by input on the owning client. Asks the server to interact with the focused actor. */
	void TryInteract();

	AActor* GetFocusedActor() const { return FocusedActor.Get(); }

	/** Fires locally when the actor in range changes (nullptr = nothing in range). Used by the prompt UI. */
	UPROPERTY(BlueprintAssignable, Category = "Interaction")
	FOnFocusedInteractableChangedSignature OnFocusedInteractableChanged;

protected:
	virtual void BeginPlay() override;

	/** Server-side sanity limit. A client further away than this cannot interact (anti-cheat). */
	UPROPERTY(EditDefaultsOnly, Category = "Interaction")
	float MaxInteractionDistance = 500.0f;

private:
	UFUNCTION()
	void HandleOwnerBeginOverlap(AActor* OverlappedActor, AActor* OtherActor);

	UFUNCTION()
	void HandleOwnerEndOverlap(AActor* OverlappedActor, AActor* OtherActor);

	void SetFocusedActor(AActor* NewFocusedActor);

	/** Reliable: a key press must never be lost. Sent at most once per F press. */
	UFUNCTION(Server, Reliable)
	void ServerInteract(AActor* TargetActor);

	TWeakObjectPtr<AActor> FocusedActor;
};

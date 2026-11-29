#pragma once

#include "AbilitySystemInterface.h"
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "GameplayTagContainer.h"
#include "Interaction/Interactable.h"
#include "StationPawn.generated.h"

class UAbilitySystemComponent;
class UGameplayAbility;
class UInputAction;
class UInputMappingContext;
class USphereComponent;

/**
 * Base class for anything a character can "get into" with F: the Mortar and the Forward Observer.
 *
 * Handles what both stations share:
 *  - occupancy (only one player at a time) and possess / un-possess,
 *  - its own Ability System Component (the abilities belong to the station, not to the player),
 *  - the exit key and the station's input mapping context,
 *  - a hook (OnLocalControlChanged) for things only the controlling player should see.
 */
UCLASS(Abstract)
class MORTARSIM_API AStationPawn : public APawn, public IAbilitySystemInterface, public IInteractable
{
	GENERATED_BODY()

public:
	AStationPawn();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IAbilitySystemInterface
	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;

	// IInteractable
	virtual bool CanInteract(const APawn* InteractingPawn) const override;
	virtual void Interact(APawn* InteractingPawn) override;
	virtual FText GetInteractionPrompt() const override;
	virtual FSimpleMulticastDelegate& OnInteractionPromptChanged() override { return InteractionPromptChanged; }

	/** Server only. Gives control back to the character that entered this station. */
	void Auth_ReleaseOperator();

	bool IsOccupied() const { return bIsOccupied; }

protected:
	virtual void BeginPlay() override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void UnPossessed() override;
	virtual void PawnClientRestart() override;
	virtual void NotifyControllerChanged() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	/** Called on every machine when control changes. bIsLocallyControlled = this machine's player now uses the station. */
	virtual void OnLocalControlChanged(bool bIsLocallyControlled) {}

	/** Server only. Activates the granted ability that has this tag. */
	bool TryActivateAbilityByTag(const FGameplayTag& AbilityTag);

	// Components ------------------------------------------------------------

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> SceneRoot;

	/** The character must be inside this sphere to see the prompt and press F. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USphereComponent> InteractionSphere;

	/** Where the character is parked (attached) while operating, so the other player sees who is using the station. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> OperatorPoint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UAbilitySystemComponent> AbilitySystemComponent;

	// Settings --------------------------------------------------------------

	/** Shown in the prompt, e.g. "Mortar". */
	UPROPERTY(EditDefaultsOnly, Category = "Station")
	FText StationDisplayName;

	/** Abilities granted to this station on the server (e.g. GA_MortarFire). */
	UPROPERTY(EditDefaultsOnly, Category = "Station")
	TArray<TSubclassOf<UGameplayAbility>> DefaultAbilities;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> InputMappingContext;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> ExitStationAction;

private:
	void HandleExitInput();

	UFUNCTION(Server, Reliable)
	void ServerExitStation();

	/** Server only. Sets bIsOccupied and runs the OnRep (the listen-server host gets no OnRep of its own). */
	void Auth_SetOccupied(bool bNewIsOccupied);

	UFUNCTION()
	void OnRep_IsOccupied();

	/** Replicated so every client can show "in use" in the prompt. */
	UPROPERTY(ReplicatedUsing = OnRep_IsOccupied)
	bool bIsOccupied = false;

	FSimpleMulticastDelegate InteractionPromptChanged;

	/** Server only. The character to return to on exit. Weak: the character may be destroyed. */
	TWeakObjectPtr<APawn> ReturnPawn;
};

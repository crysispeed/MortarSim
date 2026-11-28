#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MortarSimCharacter.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UInteractionComponent;
class USkeletalMeshComponent;
struct FInputActionValue;

/**
 * The default on-foot character every player spawns with.
 * Same first-person setup as the UE 5.7 First Person template, plus the F-key interaction.
 */
UCLASS(Abstract)
class MORTARSIM_API AMortarSimCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AMortarSimCharacter();

protected:
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	/** Runs on the owning client (and the listen-server host) when we take control of this pawn. */
	virtual void PawnClientRestart() override;

	/** Runs on every machine when control changes. Hides the arms while the player operates a station. */
	virtual void NotifyControllerChanged() override;

	// Components ------------------------------------------------------------

	/** Arms mesh, only the owner sees it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<USkeletalMeshComponent> FirstPersonMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UInteractionComponent> InteractionComponent;

	// Input -----------------------------------------------------------------

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> InputMappingContext;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> JumpAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> InteractAction;

private:
	void HandleMoveInput(const FInputActionValue& Value);
	void HandleLookInput(const FInputActionValue& Value);
	void HandleInteractInput();
};

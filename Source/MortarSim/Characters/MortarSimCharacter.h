#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MortarSimCharacter.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UInteractionComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
struct FInputActionValue;

/**
 * The default on-foot character every player spawns with.
 * Same first-person setup as the UE 5.7 First Person template, plus the F-key interaction and footsteps.
 */
UCLASS(Abstract)
class MORTARSIM_API AMortarSimCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AMortarSimCharacter();

	/**
	 * Plays one footstep at the feet. Called by UAnimNotify_Footstep, placed where the walk / jog animations put
	 * a foot down, and by Landed. Runs on every machine that animates this character; a dedicated server skips it.
	 */
	void PlayFootstep(float Volume = 1.0f) const;

protected:
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	/** Runs on the owning client (and the listen-server host) when we take control of this pawn. */
	virtual void PawnClientRestart() override;

	/** Runs on every machine when control changes. Hides the arms while the player operates a station. */
	virtual void NotifyControllerChanged() override;

	/** Server: the player leaves this body (to operate a station). It must stand still where it was parked. */
	virtual void UnPossessed() override;

	/** Every machine: the character touched the ground after a jump or a fall. */
	virtual void Landed(const FHitResult& Hit) override;

	// Components ------------------------------------------------------------

	/** Arms mesh, only the owner sees it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USkeletalMeshComponent> FirstPersonMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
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

	// Footsteps -------------------------------------------------------------

	/** One plays per step, picked at random. Empty = no footsteps. */
	UPROPERTY(EditDefaultsOnly, Category = "Footsteps")
	TArray<TObjectPtr<USoundBase>> FootstepSounds;

	/** How far steps are heard. Empty = the sound asset's own attenuation. */
	UPROPERTY(EditDefaultsOnly, Category = "Footsteps")
	TObjectPtr<USoundAttenuation> FootstepAttenuation;

	/** The landing after a jump is louder than a walking step. */
	UPROPERTY(EditDefaultsOnly, Category = "Footsteps", meta = (ClampMin = "0.0"))
	float LandingVolume = 1.5f;

private:
	void HandleMoveInput(const FInputActionValue& Value);
	void HandleLookInput(const FInputActionValue& Value);
	void HandleInteractInput();
};

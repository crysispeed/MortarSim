#pragma once

#include "CoreMinimal.h"
#include "Stations/StationPawn.h"
#include "ForwardObserverPawn.generated.h"

class UCameraComponent;
class UStaticMeshComponent;
struct FInputActionValue;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FOnLookAtUpdatedSignature, bool, bHasHit, FVector, LookAtLocation, float, Distance);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnZoomChangedSignature, float, FieldOfView);

/**
 * The forward observer (spotter) station: a spotting camera on a tripod.
 *  - Mouse looks around, mouse wheel or Q / E zoom (FOV).
 *  - L marks the point under the crosshair as the target (GAS ability GA_MarkTarget, runs on the server), C clears it.
 *  - The UI shows the coordinates and distance of the point being looked at.
 *
 * Network model: same as the mortar. The view rotation is streamed Unreliable (cosmetic, lets the other player
 * see the camera turn), marking sends the final rotation Reliable and the server does the trace itself.
 */
UCLASS(Abstract)
class MORTARSIM_API AForwardObserverPawn : public AStationPawn
{
	GENERATED_BODY()

public:
	AForwardObserverPawn();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Line trace from the view camera along the view direction. Used by the server ability and the local UI. */
	bool TraceView(FHitResult& OutHit) const;

	/** Owning client: ask the server to mark what we are looking at. */
	UFUNCTION(BlueprintCallable, Category = "Observer")
	void RequestMarkTarget();

	/** Owning client: ask the server to remove the marked target. */
	UFUNCTION(BlueprintCallable, Category = "Observer")
	void RequestClearTarget();

	float GetFieldOfView() const { return CurrentFieldOfView; }

	/** Local only, every LookAtUpdateInterval seconds while controlled. */
	UPROPERTY(BlueprintAssignable, Category = "Observer")
	FOnLookAtUpdatedSignature OnLookAtUpdated;

	/** Local only, when the zoom changes. */
	UPROPERTY(BlueprintAssignable, Category = "Observer")
	FOnZoomChangedSignature OnZoomChanged;

protected:
	virtual void BeginPlay() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void OnLocalControlChanged(bool bIsLocallyControlled) override;

	// Components ------------------------------------------------------------

	/** Rotates with the full view (yaw and pitch). The camera is attached to it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> ViewPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UCameraComponent> Camera;

	/** The tripod legs. Never moves. Seen by the other player only. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> TripodMesh;

	/** The tripod head: pans and tilts with the view, like a real one. Place it on top of the tripod in the Blueprint. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> OpticsHeadPivot;

	/**
	 * The device itself, attached to OpticsHeadPivot. Seen by the other player only (the operator looks through it).
	 * Its own location/rotation is free to set in the Blueprint, e.g. to make the lens face +X.
	 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> OpticsMesh;

	// Input -----------------------------------------------------------------

	/** Axis2D: mouse XY. */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> LookAction;

	/** Axis1D: mouse wheel, and Q / E (Pulse trigger) in IMC_ForwardObserver. */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> ZoomAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> MarkTargetAction;

	/** Removes the marked target (C). */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> ClearTargetAction;

	// Settings --------------------------------------------------------------

	/** Degrees turned per mouse unit at the widest zoom. */
	UPROPERTY(EditDefaultsOnly, Category = "Observer")
	float LookSensitivity = 2.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Observer")
	float MinViewPitch = -45.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Observer")
	float MaxViewPitch = 45.0f;

	/** Narrow FOV = strong zoom. */
	UPROPERTY(EditDefaultsOnly, Category = "Observer|Zoom")
	float MinFieldOfView = 5.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Observer|Zoom")
	float MaxFieldOfView = 40.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Observer|Zoom")
	float DefaultFieldOfView = 20.0f;

	/** FOV change per mouse wheel step. */
	UPROPERTY(EditDefaultsOnly, Category = "Observer|Zoom")
	float ZoomStep = 2.0f;

	/** How far the observer can see (cm). 100000 = 1 km. */
	UPROPERTY(EditDefaultsOnly, Category = "Observer")
	float MaxTraceDistance = 100000.0f;

	/** How often the look-at info in the UI refreshes (s). A timer, not Tick. */
	UPROPERTY(EditDefaultsOnly, Category = "Observer")
	float LookAtUpdateInterval = 0.1f;

private:
	void HandleLookInput(const FInputActionValue& Value);
	void HandleZoomInput(const FInputActionValue& Value);
	void HandleMarkTargetInput();
	void HandleClearTargetInput();

	FRotator ClampViewRotation(const FRotator& Rotation) const;
	void ApplyViewRotation(const FRotator& NewRotation);

	/** Turns the view camera and the camera on the tripod head (yaw + pitch) to ViewRotation. */
	void UpdateViewVisuals();
	void UpdateLookAtInfo();

	UFUNCTION(Server, Unreliable)
	void ServerUpdateViewRotation(FRotator NewRotation);

	UFUNCTION(Server, Reliable)
	void ServerMarkTarget(FRotator FinalRotation);

	/** Reliable: a key press, sent once. Only the observer's owner can call it, so only the observer clears the target. */
	UFUNCTION(Server, Reliable)
	void ServerClearTarget();

	UFUNCTION()
	void OnRep_ViewRotation();

	/** Relative to the actor. SkipOwner: the controlling player already has the newest value. */
	UPROPERTY(ReplicatedUsing = OnRep_ViewRotation)
	FRotator ViewRotation = FRotator::ZeroRotator;

	/** Local only, never replicated: zoom is a personal view setting. */
	float CurrentFieldOfView = 20.0f;

	FTimerHandle LookAtTimerHandle;
};

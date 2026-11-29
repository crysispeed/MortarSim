#pragma once

#include "CoreMinimal.h"
#include "Stations/StationPawn.h"
#include "MortarPawn.generated.h"

class UAudioComponent;
class UCameraComponent;
class UStaticMeshComponent;
class UTrajectoryPreviewComponent;
struct FInputActionValue;

/** Everything needed to compute one shot. Small, so it is cheap to send over the network. */
USTRUCT(BlueprintType)
struct FMortarFireSolution
{
	GENERATED_BODY()

	/** Turn left/right relative to the mortar's placed rotation (degrees). */
	UPROPERTY(BlueprintReadOnly, Category = "Mortar")
	float YawOffset = 0.0f;

	/** Barrel elevation (degrees). The case requires 45-90. Starts at 45: the flattest allowed, and the longest range. */
	UPROPERTY(BlueprintReadOnly, Category = "Mortar")
	float Pitch = 45.0f;

	/** Muzzle speed (cm/s, Unreal units). The UI shows m/s. */
	UPROPERTY(BlueprintReadOnly, Category = "Mortar")
	float LaunchSpeed = 4000.0f;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnFireSolutionChangedSignature, const FMortarFireSolution&, FireSolution);

/**
 * The mortar station.
 *  - Arrow keys turn it (yaw, limited), the UI sets pitch and speed.
 *  - The controlling player sees a dotted trajectory preview.
 *  - Space / the Fire button asks the server to fire (GAS ability GA_MortarFire).
 *
 * Network model:
 *  - Aim changes are applied locally at once, then streamed to the server with an Unreliable RPC
 *    (lets the other player see the barrel turn). When a change is finished, the final value goes Reliable.
 *  - Firing sends the final solution with a Reliable RPC. The server clamps it and runs the ability.
 */
UCLASS(Abstract)
class MORTARSIM_API AMortarPawn : public AStationPawn
{
	GENERATED_BODY()

public:
	AMortarPawn();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Owning client: set the barrel elevation (degrees). Used by the Mortar UI slider. */
	UFUNCTION(BlueprintCallable, Category = "Mortar")
	void SetLaunchPitch(float NewPitch);

	/** Owning client: set the muzzle speed (cm/s). Used by the Mortar UI speed field. */
	UFUNCTION(BlueprintCallable, Category = "Mortar")
	void SetLaunchSpeed(float NewLaunchSpeed);

	/** Owning client: ask the server to fire with the current solution. Used by Space and the Fire button. */
	UFUNCTION(BlueprintCallable, Category = "Mortar")
	void RequestFire();

	/**
	 * Owning client: an aim change is finished (arrow key released, slider let go, speed typed in).
	 * Sends the final value reliably, so a lost last packet of the unreliable aim stream cannot leave
	 * the server and the other player with an older aim.
	 */
	UFUNCTION(BlueprintCallable, Category = "Mortar")
	void CommitFireSolution();

	/** Shared by the preview and the fire ability, so the preview always matches the real shot. */
	FVector GetMuzzleLocation() const;
	FVector GetLaunchVelocity() const;

	const FMortarFireSolution& GetFireSolution() const { return FireSolution; }
	float GetMinPitch() const { return MinPitch; }
	float GetMaxPitch() const { return MaxPitch; }
	float GetMinLaunchSpeed() const { return MinLaunchSpeed; }
	float GetMaxLaunchSpeed() const { return MaxLaunchSpeed; }

	/** Fires whenever the solution changes on this machine (local input or replication). */
	UPROPERTY(BlueprintAssignable, Category = "Mortar")
	FOnFireSolutionChangedSignature OnFireSolutionChanged;

protected:
	virtual void BeginPlay() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void OnLocalControlChanged(bool bIsLocallyControlled) override;

	// Components ------------------------------------------------------------

	/** Turns left/right. The mortar mesh, the operator point and the camera are attached to it. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> YawPivot;

	/** Everything that only turns left/right: the base, the mount. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> MortarMesh;

	/** Tilts up/down to the current pitch. Place it at the barrel's hinge in the Blueprint. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> PitchPivot;

	/** The barrel. Attached to PitchPivot, so it tilts with the pitch (and turns with the yaw). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> BarrelMesh;

	/** Where the projectile spawns. Its forward (X) axis is the firing direction. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> MuzzlePoint;

	/** First-person gunner's eyes, attached to OperatorPoint (where the character stands). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UTrajectoryPreviewComponent> TrajectoryPreview;

	/**
	 * Flat ring lying on the ground where the predicted path hits (operator only, like the dashes).
	 * World-space (absolute) transform: it sits on the ground, not on the turning mortar.
	 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> ImpactMarker;

	/** Diameter of the impact ring on the ground (cm). The mesh is a 100 cm plane. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "10.0"))
	float ImpactMarkerDiameter = 600.0f;

	/**
	 * Gear sound while the barrel turns or tilts. Set a looping sound and its attenuation in the Blueprint.
	 * It plays on every machine: from local input for the operator, from replicated aim for everyone else.
	 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UAudioComponent> AimSound;

	/** The gear sound fades out when no aim change arrived for this long (s). Covers the gaps between network updates. */
	UPROPERTY(EditDefaultsOnly, Category = "Sound", meta = (ClampMin = "0.05"))
	float AimSoundStopDelay = 0.25f;

	UPROPERTY(EditDefaultsOnly, Category = "Sound", meta = (ClampMin = "0.0"))
	float AimSoundFadeTime = 0.15f;

	// Input -----------------------------------------------------------------

	/** Axis1D: Right arrow = +1, Left arrow = -1 (Negate modifier). */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> RotateAction;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> FireAction;

	// Limits ----------------------------------------------------------------

	/** Turn speed while an arrow key is held (degrees per second). */
	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float YawSpeed = 30.0f;

	/** The mortar can turn this many degrees to each side. */
	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float MaxYawOffset = 45.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float MinPitch = 45.0f;

	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float MaxPitch = 90.0f;

	/** cm/s (1000 = 10 m/s). */
	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float MinLaunchSpeed = 1000.0f;

	/** cm/s (8000 = 80 m/s, about 650 m max range at 45 degrees). */
	UPROPERTY(EditDefaultsOnly, Category = "Mortar|Limits")
	float MaxLaunchSpeed = 8000.0f;

private:
	void HandleRotateInput(const FInputActionValue& Value);
	void HandleRotateCompleted();
	void HandleFireInput();

	/** Owning client: apply a change right away, then tell the server (cosmetic stream). */
	void ChangeFireSolutionLocally(const FMortarFireSolution& NewSolution);

	/** Any machine: clamp, store, update visuals and notify listeners. */
	void ApplyFireSolution(const FMortarFireSolution& NewSolution);

	/** Keeps every value inside the limits above. Used on the client AND again on the server. */
	FMortarFireSolution ClampFireSolution(const FMortarFireSolution& Solution) const;

	void UpdateAimVisuals();
	void UpdateTrajectoryPreview();

	/** Unreliable: sent many times per second while aiming, losing one does not matter. */
	UFUNCTION(Server, Unreliable)
	void ServerUpdateFireSolution(const FMortarFireSolution& NewSolution);

	/** Reliable: the final value of an aim change (see CommitFireSolution). Sent once per change, not per frame. */
	UFUNCTION(Server, Reliable)
	void ServerCommitFireSolution(const FMortarFireSolution& FinalSolution);

	/** Reliable: a shot must never be lost. Carries the final solution so the server fires exactly what the player saw. */
	UFUNCTION(Server, Reliable)
	void ServerFire(const FMortarFireSolution& FinalSolution);

	/** Keeps the gear sound running while the barrel moves; it stops by itself AimSoundStopDelay after the last move. */
	void PlayAimSound();
	void StopAimSound();

	/** Old value from the engine: lets other players hear the gear sound only when the barrel actually moved. */
	UFUNCTION()
	void OnRep_FireSolution(const FMortarFireSolution& OldSolution);

	FTimerHandle AimSoundStopTimer;

	/** SkipOwner: the controlling player already has the newest value locally. */
	UPROPERTY(ReplicatedUsing = OnRep_FireSolution)
	FMortarFireSolution FireSolution;
};

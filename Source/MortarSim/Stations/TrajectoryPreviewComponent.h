#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "TrajectoryPreviewComponent.generated.h"

/**
 * Draws the predicted projectile path as a dashed line.
 * Each dash is an instance of one cylinder mesh, stretched and turned from one path point to the next, so the whole
 * path is still a single draw call. Dashes get wider with distance from the muzzle, so the far end stays readable.
 * Only updated on the controlling player's machine, so other players never see it.
 */
UCLASS(ClassGroup = (MortarSim), meta = (BlueprintSpawnableComponent))
class MORTARSIM_API UTrajectoryPreviewComponent : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()

public:
	UTrajectoryPreviewComponent();

	/**
	 * Simulates the ballistic path and draws it as dashes.
	 * @return true if the path hits something; OutImpact then holds where (for the impact marker).
	 */
	bool ShowPath(const FVector& StartLocation, const FVector& LaunchVelocity, AActor* IgnoredActor, FHitResult& OutImpact);

	/** Removes all dashes. */
	void HidePath();

protected:
	/** Time between two path points (s). One dash spans one step, then one step is left empty. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.01"))
	float SecondsBetweenPoints = 0.1f;

	/** Stop simulating after this many seconds even if nothing was hit. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory")
	float MaxSimulationTime = 30.0f;

	/** Radius of the simulated shell (cm). Keep it equal to the projectile's CollisionSphere radius. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.0"))
	float ProjectileRadius = 10.0f;

	/** Width of a dash at the muzzle (cm). */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.1"))
	float DashWidth = 6.0f;

	/** Extra width per meter away from the muzzle (cm), so far dashes don't thin out to nothing. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.0"))
	float DashWidthPerMeter = 0.05f;

private:
	/** The transform that stretches the dash mesh (a 100 cm cylinder along Z) from one point to the next. */
	FTransform MakeDashTransform(const FVector& From, const FVector& To, float Width) const;
};

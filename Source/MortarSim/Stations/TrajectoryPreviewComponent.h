#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "TrajectoryPreviewComponent.generated.h"

/**
 * Draws the predicted projectile path as a row of small dots.
 * All dots are instances of one mesh, so the whole path is a single draw call.
 * Only updated on the controlling player's machine, so other players never see it.
 */
UCLASS(ClassGroup = (MortarSim), meta = (BlueprintSpawnableComponent))
class MORTARSIM_API UTrajectoryPreviewComponent : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()

public:
	UTrajectoryPreviewComponent();

	/** Simulates the ballistic path and places one dot per time step. */
	void ShowPath(const FVector& StartLocation, const FVector& LaunchVelocity, AActor* IgnoredActor);

	/** Removes all dots. */
	void HidePath();

protected:
	/** Time between two dots (s). Bigger = more spacing between dots. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.01"))
	float SecondsBetweenPoints = 0.1f;

	/** Stop simulating after this many seconds even if nothing was hit. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory")
	float MaxSimulationTime = 30.0f;

	/** Radius of the simulated shell (cm). Keep it equal to the projectile's CollisionSphere radius. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory", meta = (ClampMin = "0.0"))
	float ProjectileRadius = 10.0f;

	/** Scale of each dot mesh. */
	UPROPERTY(EditDefaultsOnly, Category = "Trajectory")
	float PointScale = 0.3f;
};

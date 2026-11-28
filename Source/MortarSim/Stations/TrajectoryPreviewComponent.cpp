#include "Stations/TrajectoryPreviewComponent.h"

#include "Kismet/GameplayStatics.h"

UTrajectoryPreviewComponent::UTrajectoryPreviewComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	// Purely visual: no collision, no shadows, no navigation cost.
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCastShadow(false);
	SetCanEverAffectNavigation(false);
}

void UTrajectoryPreviewComponent::ShowPath(const FVector& StartLocation, const FVector& LaunchVelocity, AActor* IgnoredActor)
{
	// Same gravity as the projectile (world gravity, ProjectileGravityScale = 1).
	FPredictProjectilePathParams PathParams(0.0f, StartLocation, LaunchVelocity, MaxSimulationTime, ECC_Visibility, IgnoredActor);
	PathParams.bTraceWithCollision = true;
	PathParams.SimFrequency = 1.0f / SecondsBetweenPoints;

	FPredictProjectilePathResult PathResult;
	UGameplayStatics::PredictProjectilePath(this, PathParams, PathResult);

	TArray<FTransform> PointTransforms;
	PointTransforms.Reserve(PathResult.PathData.Num());
	for (const FPredictProjectilePathPointData& Point : PathResult.PathData)
	{
		PointTransforms.Emplace(FRotator::ZeroRotator, Point.Location, FVector(PointScale));
	}

	ClearInstances();
	AddInstances(PointTransforms, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ true, /*bUpdateNavigation*/ false);
}

void UTrajectoryPreviewComponent::HidePath()
{
	ClearInstances();
}

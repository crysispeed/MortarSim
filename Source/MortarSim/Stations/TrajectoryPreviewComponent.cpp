#include "Stations/TrajectoryPreviewComponent.h"

#include "Kismet/GameplayStatics.h"
#include "MortarSim.h"

namespace
{
	/** The dash mesh is the engine's basic cylinder: 100 cm wide and 100 cm tall along Z, centred on its pivot. */
	constexpr float DashMeshSizeCm = 100.0f;
}

UTrajectoryPreviewComponent::UTrajectoryPreviewComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	// Purely visual: no collision, no shadows, no navigation cost.
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCastShadow(false);
	SetCanEverAffectNavigation(false);
}

bool UTrajectoryPreviewComponent::ShowPath(const FVector& StartLocation, const FVector& LaunchVelocity, AActor* IgnoredActor, FHitResult& OutImpact)
{
	// Same as the real shell: world gravity (ProjectileGravityScale = 1), the same radius, and the same collision
	// (the Projectile channel), so the path ends exactly where the shell would hit: ground, props or a player.
	// IgnoredActor = the mortar, which the shell ignores too.
	FPredictProjectilePathParams PathParams(ProjectileRadius, StartLocation, LaunchVelocity, MaxSimulationTime,
		MortarSimCollision::Projectile, IgnoredActor);
	PathParams.bTraceWithCollision = true;
	PathParams.SimFrequency = 1.0f / SecondsBetweenPoints;

	FPredictProjectilePathResult PathResult;
	UGameplayStatics::PredictProjectilePath(this, PathParams, PathResult);

	// One dash from point i to point i + 1, then a gap to point i + 2.
	const TArray<FPredictProjectilePathPointData>& Points = PathResult.PathData;
	TArray<FTransform> DashTransforms;
	DashTransforms.Reserve(Points.Num() / 2 + 1);
	for (int32 Index = 0; Index + 1 < Points.Num(); Index += 2)
	{
		const FVector& From = Points[Index].Location;
		const FVector& To = Points[Index + 1].Location;
		const float MetersFromMuzzle = FVector::Dist(StartLocation, From) / 100.0f;
		DashTransforms.Add(MakeDashTransform(From, To, DashWidth + MetersFromMuzzle * DashWidthPerMeter));
	}

	ClearInstances();
	AddInstances(DashTransforms, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ true, /*bUpdateNavigation*/ false);

	OutImpact = PathResult.HitResult;
	return PathResult.HitResult.bBlockingHit;
}

void UTrajectoryPreviewComponent::HidePath()
{
	ClearInstances();
}

FTransform UTrajectoryPreviewComponent::MakeDashTransform(const FVector& From, const FVector& To, float Width) const
{
	// The dash mesh is a 100 cm cylinder along Z, centred on its pivot: put its centre halfway,
	// point its Z axis from From to To, and stretch it to Width across and the gap's length along.
	const FVector Location = (From + To) * 0.5f;
	const FRotator Rotation = FRotationMatrix::MakeFromZ(To - From).Rotator();
	const float Across = Width / DashMeshSizeCm;
	const FVector Scale(Across, Across, FVector::Dist(From, To) / DashMeshSizeCm);
	
	return FTransform(Rotation, Location, Scale);
}

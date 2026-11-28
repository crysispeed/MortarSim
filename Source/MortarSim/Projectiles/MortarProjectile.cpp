#include "Projectiles/MortarProjectile.h"

#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "GameFramework/ProjectileMovementComponent.h"

AMortarProjectile::AMortarProjectile()
{
	PrimaryActorTick.bCanEverTick = false;

	// Networking: replicate the actor and its movement.
	// Always relevant because mortar ranges (hundreds of meters) are larger than the default net cull distance.
	bReplicates = true;
	SetReplicateMovement(true);
	bAlwaysRelevant = true;

	// Safety net: a shell that never hits anything is removed after 30 s.
	InitialLifeSpan = 30.0f;

	CollisionSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CollisionSphere"));
	CollisionSphere->InitSphereRadius(10.0f);
	CollisionSphere->SetCollisionProfileName(TEXT("Projectile"));
	RootComponent = CollisionSphere;

	ProjectileMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ProjectileMesh"));
	ProjectileMesh->SetupAttachment(CollisionSphere);
	ProjectileMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	ProjectileMovement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("ProjectileMovement"));
	ProjectileMovement->UpdatedComponent = CollisionSphere;
	// InitialSpeed 0 = "use the Velocity I give you as it is" (set in InitLaunchVelocity).
	ProjectileMovement->InitialSpeed = 0.0f;
	ProjectileMovement->MaxSpeed = 0.0f;
	ProjectileMovement->bInitialVelocityInLocalSpace = false;
	ProjectileMovement->ProjectileGravityScale = 1.0f;
	ProjectileMovement->bRotationFollowsVelocity = true;
	ProjectileMovement->bShouldBounce = false;
}

void AMortarProjectile::InitLaunchVelocity(const FVector& LaunchVelocity)
{
	ProjectileMovement->Velocity = LaunchVelocity;
}

void AMortarProjectile::BeginPlay()
{
	Super::BeginPlay();

	// Do not collide with the mortar that fired us.
	if (AActor* MortarOwner = GetOwner())
	{
		CollisionSphere->IgnoreActorWhenMoving(MortarOwner, true);
	}

	// Only the server decides what was hit.
	if (HasAuthority())
	{
		CollisionSphere->OnComponentHit.AddDynamic(this, &AMortarProjectile::HandleHit);
	}
}

void AMortarProjectile::PostNetReceiveVelocity(const FVector& NewVelocity)
{
	Super::PostNetReceiveVelocity(NewVelocity);

	ProjectileMovement->Velocity = NewVelocity;
}

void AMortarProjectile::HandleHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComponent,
	FVector NormalImpulse, const FHitResult& Hit)
{
	if (bHasImpacted)
	{
		return;
	}
	bHasImpacted = true;

	MulticastImpact(Hit.ImpactPoint);

	// Keep the actor alive a bit so the multicast arrives before the actor is destroyed on clients.
	SetLifeSpan(ImpactLingerTime);
}

void AMortarProjectile::MulticastImpact_Implementation(FVector_NetQuantize ImpactLocation)
{
	// Everyone snaps to the server's impact point, so all players see the impact at the same spot.
	ProjectileMovement->StopMovementImmediately();
	SetActorLocation(ImpactLocation);
	SetActorEnableCollision(false);
	ProjectileMesh->SetVisibility(false);

	[[maybe_unused]] const bool bPlayedEffect = OneShotEffect::Play(this, ImpactEffect, ImpactLocation, FRotator::ZeroRotator);

#if ENABLE_DRAW_DEBUG
	if (!bPlayedEffect && GetNetMode() != NM_DedicatedServer)
	{
		DrawDebugSphere(GetWorld(), ImpactLocation, ImpactDebugRadius, 16, FColor::Orange, false, ImpactLingerTime);
	}
#endif

	ReceiveImpact(ImpactLocation);
}

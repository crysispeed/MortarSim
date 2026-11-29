#include "Projectiles/MortarProjectile.h"

#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "GameplayCueManager.h"
#include "MortarSimGameplayTags.h"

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
	CollisionSphere->InitSphereRadius(10.0f);   // keep equal to UTrajectoryPreviewComponent::ProjectileRadius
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

	MulticastImpact(Hit.ImpactPoint, Hit.ImpactNormal);

	// Keep the actor alive a bit so the multicast arrives before the actor is destroyed on clients.
	SetLifeSpan(ImpactLingerTime);
}

void AMortarProjectile::MulticastImpact_Implementation(FVector_NetQuantize ImpactLocation, FVector_NetQuantizeNormal ImpactNormal)
{
	// Everyone snaps to the server's impact point, so all players see the impact at the same spot.
	ProjectileMovement->StopMovementImmediately();
	SetActorLocation(ImpactLocation);
	SetActorEnableCollision(false);
	ProjectileMesh->SetVisibility(false);

	// Explosion + sound (GC_Mortar_Impact), played locally: this multicast is already reliable and reaches every
	// machine, so the cue needs no replication of its own (a replicated GAS cue is unreliable and could be lost).
	FGameplayCueParameters CueParameters;
	CueParameters.Location = ImpactLocation;
	CueParameters.Normal = ImpactNormal;
	CueParameters.Instigator = GetInstigator();
	CueParameters.EffectCauser = this;
	UGameplayCueManager::ExecuteGameplayCue_NonReplicated(this, MortarSimGameplayTags::GameplayCue_Mortar_Impact, CueParameters);

	ReceiveImpact(ImpactLocation);
}

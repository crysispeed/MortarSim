#include "Projectiles/MortarProjectile.h"

#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "MortarSim.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "TimerManager.h"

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

	// Visuals only: a dedicated server has no screen.
	if (GetNetMode() != NM_DedicatedServer)
	{
		if (ImpactEffect)
		{
			// Not attached: the effect plays on after this actor is destroyed. Auto-destroys once it has finished.
			UNiagaraComponent* Explosion = UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, ImpactEffect, ImpactLocation,
				FRotator::ZeroRotator, FVector(ImpactEffectScale), /*bAutoDestroy*/ true);

			// Stop emitting after ImpactEffectDuration, so a looping system plays only once. The timer lives on the
			// world and is bound weakly to the effect, so it still fires after this projectile is gone.
			if (Explosion)
			{
				ScaleImpactEffectSizes(Explosion);

				FTimerHandle StopHandle;
				GetWorldTimerManager().SetTimer(StopHandle,
					FTimerDelegate::CreateWeakLambda(Explosion, [Explosion]() { Explosion->Deactivate(); }),
					ImpactEffectDuration, /*bLoop*/ false);
			}
		}
#if ENABLE_DRAW_DEBUG
		else
		{
			DrawDebugSphere(GetWorld(), ImpactLocation, ImpactDebugRadius, 16, FColor::Orange, false, ImpactLingerTime);
		}
#endif
	}

	ReceiveImpact(ImpactLocation);
}

void AMortarProjectile::ScaleImpactEffectSizes(UNiagaraComponent* Effect) const
{
	// The system's exposed (user) parameters hold the defaults the effect was authored with.
	const FNiagaraUserRedirectionParameterStore& Defaults = ImpactEffect->GetExposedParameters();

	for (const FName& ParameterName : ImpactEffectSizeParameters)
	{
		const FName UserName(*(TEXT("User.") + ParameterName.ToString()));

		const FNiagaraVariable FloatParameter(FNiagaraTypeDefinition::GetFloatDef(), UserName);
		const FNiagaraVariable Vector2Parameter(FNiagaraTypeDefinition::GetVec2Def(), UserName);
		const FNiagaraVariable Vector3Parameter(FNiagaraTypeDefinition::GetVec3Def(), UserName);

		if (Defaults.IndexOf(FloatParameter) != INDEX_NONE)
		{
			Effect->SetVariableFloat(ParameterName, Defaults.GetParameterValue<float>(FloatParameter) * ImpactEffectScale);
		}
		else if (Defaults.IndexOf(Vector2Parameter) != INDEX_NONE)
		{
			const FVector2f Size = Defaults.GetParameterValue<FVector2f>(Vector2Parameter);
			Effect->SetVariableVec2(ParameterName, FVector2D(Size) * ImpactEffectScale);
		}
		else if (Defaults.IndexOf(Vector3Parameter) != INDEX_NONE)
		{
			const FVector3f Size = Defaults.GetParameterValue<FVector3f>(Vector3Parameter);
			Effect->SetVariableVec3(ParameterName, FVector(Size) * ImpactEffectScale);
		}
		else
		{
			UE_LOG(LogMortarSim, Warning, TEXT("%s: %s has no float/vector user parameter '%s' to scale."),
				*GetName(), *GetNameSafe(ImpactEffect), *ParameterName.ToString());
		}
	}
}

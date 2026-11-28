#pragma once

#include "CoreMinimal.h"
#include "Effects/OneShotEffect.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "MortarProjectile.generated.h"

class UProjectileMovementComponent;
class USphereComponent;
class UStaticMeshComponent;

/**
 * The mortar shell. Spawned only by the server (GA_MortarFire) and replicated to everyone.
 * The ProjectileMovementComponent applies gravity, so the shell follows a real parabola.
 * The server decides the impact and tells every client exactly where it happened.
 */
UCLASS(Abstract)
class MORTARSIM_API AMortarProjectile : public AActor
{
	GENERATED_BODY()

public:
	AMortarProjectile();

	/** Server only. Must be called between SpawnActorDeferred and FinishSpawning. */
	void InitLaunchVelocity(const FVector& LaunchVelocity);

protected:
	virtual void BeginPlay() override;

	/** Called on clients when the replicated movement (location + velocity) arrives. */
	virtual void PostNetReceiveVelocity(const FVector& NewVelocity) override;

	/** Hook for extra Blueprint effects (e.g. sound). Runs on every machine, after the impact effect. */
	UFUNCTION(BlueprintImplementableEvent, Category = "Projectile", meta = (DisplayName = "On Impact"))
	void ReceiveImpact(const FVector& ImpactLocation);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USphereComponent> CollisionSphere;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> ProjectileMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UProjectileMovementComponent> ProjectileMovement;

	/** How long the projectile stays (hidden) after impact, so the impact RPC reaches everyone. */
	UPROPERTY(EditDefaultsOnly, Category = "Projectile")
	float ImpactLingerTime = 3.0f;

	/** Explosion, played at the server's impact point on every machine with a screen. */
	UPROPERTY(EditDefaultsOnly, Category = "Effects")
	FOneShotEffect ImpactEffect;

	/** Radius of the debug sphere drawn at the impact point when ImpactEffect has no system (development builds only). */
	UPROPERTY(EditDefaultsOnly, Category = "Effects")
	float ImpactDebugRadius = 200.0f;

private:
	UFUNCTION()
	void HandleHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComponent, FVector NormalImpulse, const FHitResult& Hit);

	/** Reliable: happens once per shot and every player must see the impact. */
	UFUNCTION(NetMulticast, Reliable)
	void MulticastImpact(FVector_NetQuantize ImpactLocation);

	/** Server only. Guards against hitting twice. */
	bool bHasImpacted = false;
};

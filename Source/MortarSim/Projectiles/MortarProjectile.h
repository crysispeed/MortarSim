#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "MortarProjectile.generated.h"

class UNiagaraComponent;
class UNiagaraSystem;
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

	/** Explosion spawned at the impact point on every machine with a screen. */
	UPROPERTY(EditDefaultsOnly, Category = "Impact")
	TObjectPtr<UNiagaraSystem> ImpactEffect;

	/**
	 * Uniform scale of the explosion. Scales the effect's transform (spread, speeds of local-space emitters)
	 * and the user parameters listed in ImpactEffectSizeParameters (sprite sizes, which ignore the transform).
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Impact", meta = (ClampMin = "0.1"))
	float ImpactEffectScale = 1.0f;

	/**
	 * Names of the effect's user parameters that hold a size (without "User."), e.g. EXP_Size.
	 * Each one is set to its default value x ImpactEffectScale. Float, Vector2 and Vector3 parameters are supported.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Impact")
	TArray<FName> ImpactEffectSizeParameters;

	/**
	 * How long the explosion keeps emitting (s). The effect is stopped after this, so a looping system
	 * (like the Fire_EXP pack's) plays once; particles already alive still finish, then it removes itself.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Impact", meta = (ClampMin = "0.1"))
	float ImpactEffectDuration = 1.0f;

	/** Radius of the debug sphere drawn at the impact point when no ImpactEffect is set (development builds only). */
	UPROPERTY(EditDefaultsOnly, Category = "Impact")
	float ImpactDebugRadius = 200.0f;

private:
	/** Multiplies the size user parameters of a freshly spawned impact effect by ImpactEffectScale. */
	void ScaleImpactEffectSizes(UNiagaraComponent* Effect) const;

	UFUNCTION()
	void HandleHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComponent, FVector NormalImpulse, const FHitResult& Hit);

	/** Reliable: happens once per shot and every player must see the impact. */
	UFUNCTION(NetMulticast, Reliable)
	void MulticastImpact(FVector_NetQuantize ImpactLocation);

	/** Server only. Guards against hitting twice. */
	bool bHasImpacted = false;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TargetMarker.generated.h"

struct FMarkedTargetInfo;
class UStaticMeshComponent;

/**
 * The visible target marker (a tall beam). Do not place it in the level:
 * AMortarSimGameState spawns one locally on every machine that has a screen.
 *
 * It is NOT replicated: each machine moves its own copy whenever the GameState says the target changed.
 * The data is replicated once (in the GameState), the visuals are local. No extra network traffic.
 */
UCLASS(Abstract)
class MORTARSIM_API ATargetMarker : public AActor
{
	GENERATED_BODY()

public:
	ATargetMarker();

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> MarkerMesh;

private:
	UFUNCTION()
	void HandleMarkedTargetChanged(const FMarkedTargetInfo& TargetInfo);
};

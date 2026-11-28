#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TargetMarker.generated.h"

struct FMarkedTargetInfo;
class UStaticMeshComponent;

/**
 * The visible target marker (a tall beam). Place one in the level (level content, like the ambient sound).
 * It is hidden until the observer marks a target.
 *
 * It is NOT replicated: every machine has its own copy of the placed actor and moves it whenever the GameState
 * says the target changed. The data is replicated once (in the GameState), the visuals are local.
 * No extra network traffic, and the GameState stays data only.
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

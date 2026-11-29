#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimNotifies/AnimNotify.h"
#include "AnimNotify_Footstep.generated.h"

/**
 * Marks the moment a foot touches the ground in a walk / jog animation; the character plays the sound
 * (AMortarSimCharacter::PlayFootstep), so the sounds and their settings live in one place.
 * Tools/setup_footsteps.py adds these at the animations' foot sync markers.
 */
UCLASS(meta = (DisplayName = "Footstep"))
class MORTARSIM_API UAnimNotify_Footstep : public UAnimNotify
{
	GENERATED_BODY()

public:
	virtual void Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference) override;
};

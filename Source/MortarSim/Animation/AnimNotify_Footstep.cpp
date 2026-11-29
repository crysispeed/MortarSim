#include "Animation/AnimNotify_Footstep.h"

#include "Characters/MortarSimCharacter.h"
#include "Components/SkeletalMeshComponent.h"

void UAnimNotify_Footstep::Notify(USkeletalMeshComponent* MeshComp, UAnimSequenceBase* Animation, const FAnimNotifyEventReference& EventReference)
{
	Super::Notify(MeshComp, Animation, EventReference);

	// The owner is our character in the game. In the animation editor's preview it is not, so the preview stays silent.
	if (const AMortarSimCharacter* Character = MeshComp ? Cast<AMortarSimCharacter>(MeshComp->GetOwner()) : nullptr)
	{
		Character->PlayFootstep();
	}
}

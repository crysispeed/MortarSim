#include "Characters/MortarSimCharacter.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MortarSimPlayerController.h"
#include "EnhancedInputComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputActionValue.h"
#include "Interaction/InteractionComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

AMortarSimCharacter::AMortarSimCharacter()
{
	PrimaryActorTick.bCanEverTick = false;

	GetCapsuleComponent()->InitCapsuleSize(34.0f, 96.0f);

	// First person arms: only visible to the player controlling this character.
	FirstPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("FirstPersonMesh"));
	FirstPersonMesh->SetupAttachment(GetMesh());
	FirstPersonMesh->SetOnlyOwnerSee(true);
	FirstPersonMesh->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
	FirstPersonMesh->SetCollisionProfileName(TEXT("NoCollision"));

	// Camera sits on the head bone of the arms mesh (same values as the 5.7 template).
	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(FirstPersonMesh, FName("head"));
	FirstPersonCamera->SetRelativeLocationAndRotation(FVector(-2.8f, 5.89f, 0.0f), FRotator(0.0f, 90.0f, -90.0f));
	FirstPersonCamera->bUsePawnControlRotation = true;
	FirstPersonCamera->bEnableFirstPersonFieldOfView = true;
	FirstPersonCamera->bEnableFirstPersonScale = true;
	FirstPersonCamera->FirstPersonFieldOfView = 70.0f;
	FirstPersonCamera->FirstPersonScale = 0.6f;

	// Full body: other players see it, the owner does not.
	GetMesh()->SetOwnerNoSee(true);
	GetMesh()->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::WorldSpaceRepresentation;

	GetCharacterMovement()->BrakingDecelerationFalling = 1500.0f;
	GetCharacterMovement()->AirControl = 0.5f;

	InteractionComponent = CreateDefaultSubobject<UInteractionComponent>(TEXT("InteractionComponent"));
}

void AMortarSimCharacter::PawnClientRestart()
{
	Super::PawnClientRestart();

	if (AMortarSimPlayerController* PlayerController = GetController<AMortarSimPlayerController>())
	{
		PlayerController->SetPawnMappingContext(InputMappingContext);
	}
}

void AMortarSimCharacter::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();

	// While parked at a station the character stays owned by its player (see AStationPawn::Interact),
	// so the OnlyOwnerSee arms would float in front of the station camera. Show them only while controlled.
	FirstPersonMesh->SetVisibility(IsLocallyControlled());
}

void AMortarSimCharacter::UnPossessed()
{
	Super::UnPossessed();

	// Without a controller the server stops simulating this character, but the other machines keep
	// predicting it (gravity, walking to the floor) and would show it on the ground below the operator point.
	// Movement mode None replicates, so every machine leaves it exactly where the station parked it.
	// Coming back, ACharacter::Restart (run on every possession) restores the default movement mode.
	GetCharacterMovement()->DisableMovement();
}

void AMortarSimCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);

	PlayFootstep(LandingVolume);
}

void AMortarSimCharacter::PlayFootstep(float Volume) const
{
	if (FootstepSounds.IsEmpty() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	USoundBase* Sound = FootstepSounds[FMath::RandRange(0, FootstepSounds.Num() - 1)];
	if (!Sound)
	{
		return;
	}

	// At the feet (bottom of the capsule), with a little random pitch so repeated steps don't sound identical.
	const FVector FeetLocation = GetActorLocation() - FVector(0.0f, 0.0f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const float Pitch = FMath::FRandRange(0.95f, 1.05f);
	UGameplayStatics::PlaySoundAtLocation(this, Sound, FeetLocation, FRotator::ZeroRotator, Volume, Pitch, /*StartTime*/ 0.0f, FootstepAttenuation);
}

void AMortarSimCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!EnhancedInput)
	{
		return;
	}

	EnhancedInput->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AMortarSimCharacter::HandleMoveInput);
	EnhancedInput->BindAction(LookAction, ETriggerEvent::Triggered, this, &AMortarSimCharacter::HandleLookInput);
	EnhancedInput->BindAction(JumpAction, ETriggerEvent::Started, this, &ACharacter::Jump);
	EnhancedInput->BindAction(JumpAction, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
	EnhancedInput->BindAction(InteractAction, ETriggerEvent::Started, this, &AMortarSimCharacter::HandleInteractInput);
}

void AMortarSimCharacter::HandleMoveInput(const FInputActionValue& Value)
{
	const FVector2D MoveAxis = Value.Get<FVector2D>();
	AddMovementInput(GetActorRightVector(), MoveAxis.X);
	AddMovementInput(GetActorForwardVector(), MoveAxis.Y);
}

void AMortarSimCharacter::HandleLookInput(const FInputActionValue& Value)
{
	const FVector2D LookAxis = Value.Get<FVector2D>();
	AddControllerYawInput(LookAxis.X);
	AddControllerPitchInput(LookAxis.Y);
}

void AMortarSimCharacter::HandleInteractInput()
{
	InteractionComponent->TryInteract();
}

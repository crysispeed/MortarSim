#include "Stations/StationPawn.h"

#include "AbilitySystemComponent.h"
#include "Abilities/GameplayAbility.h"
#include "Components/SphereComponent.h"
#include "Core/MortarSimPlayerController.h"
#include "EnhancedInputComponent.h"
#include "MortarSim.h"
#include "Net/UnrealNetwork.h"

#define LOCTEXT_NAMESPACE "StationPawn"

AStationPawn::AStationPawn()
{
	PrimaryActorTick.bCanEverTick = false;

	// Networking: only two stations exist and both players always need them, so keep them always relevant.
	// They change rarely (aim updates only), so 30 updates/s is plenty.
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(30.0f);

	// Placed pawns get an AI controller by default. That would make the station look "occupied".
	AutoPossessAI = EAutoPossessAI::Disabled;

	// The station turns its own parts (yaw pivot, view pivot). The actor itself never follows the controller.
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

#if WITH_EDITORONLY_DATA
	// World Partition: keep the station loaded no matter where the players are.
	bIsSpatiallyLoaded = false;
#endif

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	RootComponent = SceneRoot;

	InteractionSphere = CreateDefaultSubobject<USphereComponent>(TEXT("InteractionSphere"));
	InteractionSphere->SetupAttachment(SceneRoot);
	InteractionSphere->InitSphereRadius(250.0f);
	InteractionSphere->SetCollisionProfileName(TEXT("Trigger"));

	OperatorPoint = CreateDefaultSubobject<USceneComponent>(TEXT("OperatorPoint"));
	OperatorPoint->SetupAttachment(SceneRoot);
	// Capsule centre is 96 cm above the ground.
	OperatorPoint->SetRelativeLocation(FVector(-100.0f, 150.0f, 100.0f));

	AbilitySystemComponent = CreateDefaultSubobject<UAbilitySystemComponent>(TEXT("AbilitySystemComponent"));
	AbilitySystemComponent->SetIsReplicated(true);
	// Mixed: the controlling player receives full Gameplay Effect info (cooldowns), others only tags.
	AbilitySystemComponent->SetReplicationMode(EGameplayEffectReplicationMode::Mixed);
}

void AStationPawn::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AStationPawn, bIsOccupied);
}

UAbilitySystemComponent* AStationPawn::GetAbilitySystemComponent() const
{
	return AbilitySystemComponent;
}

void AStationPawn::BeginPlay()
{
	Super::BeginPlay();

	// The station is both the owner and the avatar of its own ASC.
	AbilitySystemComponent->InitAbilityActorInfo(this, this);

	// Abilities are only ever granted by the server.
	if (HasAuthority())
	{
		for (const TSubclassOf<UGameplayAbility>& AbilityClass : DefaultAbilities)
		{
			if (AbilityClass)
			{
				AbilitySystemComponent->GiveAbility(FGameplayAbilitySpec(AbilityClass, 1, INDEX_NONE, this));
			}
		}
	}
}

bool AStationPawn::CanInteract(const APawn* InteractingPawn) const
{
	return IsValid(InteractingPawn) && !bIsOccupied;
}

void AStationPawn::Interact(APawn* InteractingPawn)
{
	if (!HasAuthority() || !IsValid(InteractingPawn))
	{
		return;
	}

	AController* OperatorController = InteractingPawn->GetController();
	if (!OperatorController)
	{
		return;
	}

	ReturnPawn = InteractingPawn;

	// Park the character next to the station. Its movement is replicated, so the other player sees it there.
	InteractingPawn->SetActorLocationAndRotation(OperatorPoint->GetComponentLocation(), OperatorPoint->GetComponentRotation(),
		false, nullptr, ETeleportType::TeleportPhysics);

	// Possess() un-possesses the character automatically and switches the camera to this pawn.
	OperatorController->Possess(this);

	// Un-possessing cleared the character's owner. Keep it owned by the same player, so its body mesh
	// (OwnerNoSee) stays hidden from that player's first-person station camera but visible to everyone else.
	InteractingPawn->SetOwner(OperatorController);
}

FText AStationPawn::GetInteractionPrompt() const
{
	if (bIsOccupied)
	{
		return FText::Format(LOCTEXT("StationInUse", "{0} is in use"), StationDisplayName);
	}
	return FText::Format(LOCTEXT("StationUse", "Press F to operate {0}"), StationDisplayName);
}

void AStationPawn::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);

	Auth_SetOccupied(true);

	// The ASC caches the controller. Refresh it now that a player controls us.
	AbilitySystemComponent->RefreshAbilityActorInfo();
}

void AStationPawn::UnPossessed()
{
	Super::UnPossessed();

	if (HasAuthority())
	{
		Auth_SetOccupied(false);
	}
}

void AStationPawn::Auth_SetOccupied(bool bNewIsOccupied)
{
	bIsOccupied = bNewIsOccupied;
	OnRep_IsOccupied();
}

void AStationPawn::OnRep_IsOccupied()
{
	// "Press F to operate" <-> "in use": tell any prompt that is showing this station to refresh.
	InteractionPromptChanged.Broadcast();
}

void AStationPawn::PawnClientRestart()
{
	Super::PawnClientRestart();

	if (AMortarSimPlayerController* PlayerController = GetController<AMortarSimPlayerController>())
	{
		PlayerController->SetPawnMappingContext(InputMappingContext);
	}
}

void AStationPawn::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();

	OnLocalControlChanged(IsLocallyControlled());
}

void AStationPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		EnhancedInput->BindAction(ExitStationAction, ETriggerEvent::Started, this, &AStationPawn::HandleExitInput);
	}
}

void AStationPawn::HandleExitInput()
{
	ServerExitStation();
}

void AStationPawn::ServerExitStation_Implementation()
{
	Auth_ReleaseOperator();
}

void AStationPawn::Auth_ReleaseOperator()
{
	if (!HasAuthority())
	{
		return;
	}

	AController* CurrentController = GetController();
	APawn* PawnToReturnTo = ReturnPawn.Get();
	ReturnPawn.Reset();

	if (!CurrentController)
	{
		return;
	}

	if (IsValid(PawnToReturnTo))
	{
		CurrentController->Possess(PawnToReturnTo);
	}
	else
	{
		CurrentController->UnPossess();
	}
}

bool AStationPawn::TryActivateAbilityByTag(const FGameplayTag& AbilityTag)
{
	const bool bActivated = AbilitySystemComponent->TryActivateAbilitiesByTag(FGameplayTagContainer(AbilityTag));
	if (!bActivated)
	{
		UE_LOG(LogMortarSim, Verbose, TEXT("%s: could not activate %s (not granted, or still on cooldown)."), *GetName(), *AbilityTag.ToString());
	}
	return bActivated;
}

#undef LOCTEXT_NAMESPACE

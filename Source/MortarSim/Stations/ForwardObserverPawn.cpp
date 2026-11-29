#include "Stations/ForwardObserverPawn.h"

#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MortarSimGameState.h"
#include "Engine/CollisionProfile.h"
#include "EnhancedInputComponent.h"
#include "InputActionValue.h"
#include "MortarSimGameplayTags.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

AForwardObserverPawn::AForwardObserverPawn()
{
	ViewPivot = CreateDefaultSubobject<USceneComponent>(TEXT("ViewPivot"));
	ViewPivot->SetupAttachment(SceneRoot);
	ViewPivot->SetRelativeLocation(FVector(0.0f, 0.0f, 160.0f));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(ViewPivot);
	Camera->bUsePawnControlRotation = false;

	TripodMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TripodMesh"));
	TripodMesh->SetupAttachment(SceneRoot);
	TripodMesh->SetOwnerNoSee(true);
	// Solid, like the mortar's base: players walk around it, and the other player's shells can hit it.
	// The observer's own view trace ignores this actor (TraceView), so it never blocks what the observer marks.
	TripodMesh->SetCollisionProfileName(UCollisionProfile::BlockAllDynamic_ProfileName);
	TripodMesh->SetGenerateOverlapEvents(false);

	OpticsHeadPivot = CreateDefaultSubobject<USceneComponent>(TEXT("OpticsHeadPivot"));
	OpticsHeadPivot->SetupAttachment(SceneRoot);

	OpticsMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OpticsMesh"));
	OpticsMesh->SetupAttachment(OpticsHeadPivot);
	OpticsMesh->SetOwnerNoSee(true);
	OpticsMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	OpticsMesh->SetGenerateOverlapEvents(false);
}

void AForwardObserverPawn::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION(AForwardObserverPawn, ViewRotation, COND_SkipOwner);
}

void AForwardObserverPawn::BeginPlay()
{
	Super::BeginPlay();

	CurrentFieldOfView = DefaultFieldOfView;
	Camera->SetFieldOfView(CurrentFieldOfView);
}

void AForwardObserverPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		EnhancedInput->BindAction(LookAction, ETriggerEvent::Triggered, this, &AForwardObserverPawn::HandleLookInput);
		EnhancedInput->BindAction(ZoomAction, ETriggerEvent::Triggered, this, &AForwardObserverPawn::HandleZoomInput);
		EnhancedInput->BindAction(MarkTargetAction, ETriggerEvent::Started, this, &AForwardObserverPawn::HandleMarkTargetInput);
		EnhancedInput->BindAction(ClearTargetAction, ETriggerEvent::Started, this, &AForwardObserverPawn::HandleClearTargetInput);
	}
}

void AForwardObserverPawn::OnLocalControlChanged(bool bIsLocallyControlled)
{
	if (bIsLocallyControlled)
	{
		// Every time someone enters, the view starts at the default zoom.
		CurrentFieldOfView = DefaultFieldOfView;
		Camera->SetFieldOfView(CurrentFieldOfView);
		OnZoomChanged.Broadcast(CurrentFieldOfView);

		GetWorldTimerManager().SetTimer(LookAtTimerHandle, this, &AForwardObserverPawn::UpdateLookAtInfo, LookAtUpdateInterval, true);
	}
	else
	{
		GetWorldTimerManager().ClearTimer(LookAtTimerHandle);
	}
}

// ---------------------------------------------------------------------------
// Input (owning client)
// ---------------------------------------------------------------------------

void AForwardObserverPawn::HandleLookInput(const FInputActionValue& Value)
{
	const FVector2D LookAxis = Value.Get<FVector2D>();

	// Zoomed in = slower turning, so aiming stays precise.
	const float ZoomScale = CurrentFieldOfView / MaxFieldOfView;

	FRotator NewRotation = ViewRotation;
	NewRotation.Yaw += LookAxis.X * LookSensitivity * ZoomScale;
	NewRotation.Pitch += LookAxis.Y * LookSensitivity * ZoomScale;
	ApplyViewRotation(ClampViewRotation(NewRotation));

	if (!HasAuthority())
	{
		ServerUpdateViewRotation(ViewRotation);
	}
}

void AForwardObserverPawn::HandleZoomInput(const FInputActionValue& Value)
{
	const float ZoomAxis = Value.Get<float>();   // +1 wheel up, -1 wheel down
	CurrentFieldOfView = FMath::Clamp(CurrentFieldOfView - (ZoomAxis * ZoomStep), MinFieldOfView, MaxFieldOfView);
	Camera->SetFieldOfView(CurrentFieldOfView);
	OnZoomChanged.Broadcast(CurrentFieldOfView);
}

void AForwardObserverPawn::HandleMarkTargetInput()
{
	RequestMarkTarget();
}

void AForwardObserverPawn::RequestMarkTarget()
{
	ServerMarkTarget(ViewRotation);
}

void AForwardObserverPawn::HandleClearTargetInput()
{
	RequestClearTarget();
}

void AForwardObserverPawn::RequestClearTarget()
{
	ServerClearTarget();
}

// ---------------------------------------------------------------------------
// Server RPCs
// ---------------------------------------------------------------------------

void AForwardObserverPawn::ServerUpdateViewRotation_Implementation(FRotator NewRotation)
{
	ApplyViewRotation(ClampViewRotation(NewRotation));
}

void AForwardObserverPawn::ServerMarkTarget_Implementation(FRotator FinalRotation)
{
	// Use exactly the rotation the player saw when pressing L, then let the ability trace on the server.
	ApplyViewRotation(ClampViewRotation(FinalRotation));
	TryActivateAbilityByTag(MortarSimGameplayTags::Ability_Observer_MarkTarget);
}

void AForwardObserverPawn::ServerClearTarget_Implementation()
{
	if (AMortarSimGameState* GameState = GetWorld()->GetGameState<AMortarSimGameState>())
	{
		GameState->Auth_ClearMarkedTarget();
	}
}

// ---------------------------------------------------------------------------
// Shared
// ---------------------------------------------------------------------------

FRotator AForwardObserverPawn::ClampViewRotation(const FRotator& Rotation) const
{
	FRotator ClampedRotation = Rotation;
	// An FRotator sent over the network arrives with its axes in 0..360 (looking down 20 deg becomes 340 deg).
	// Bring the pitch back to -180..180 first, otherwise the clamp turns 340 into +45 and the server looks at the sky.
	ClampedRotation.Pitch = FMath::Clamp(FRotator::NormalizeAxis(ClampedRotation.Pitch), MinViewPitch, MaxViewPitch);
	ClampedRotation.Yaw = FRotator::NormalizeAxis(ClampedRotation.Yaw);
	ClampedRotation.Roll = 0.0f;
	return ClampedRotation;
}

void AForwardObserverPawn::ApplyViewRotation(const FRotator& NewRotation)
{
	ViewRotation = NewRotation;
	UpdateViewVisuals();
}

void AForwardObserverPawn::OnRep_ViewRotation()
{
	// Other players: turn the camera on its tripod to where the observer is looking.
	UpdateViewVisuals();
}

void AForwardObserverPawn::UpdateViewVisuals()
{
	ViewPivot->SetRelativeRotation(ViewRotation);
	// The tripod stays put; only its head (with the device on it) pans and tilts.
	OpticsHeadPivot->SetRelativeRotation(ViewRotation);
}

bool AForwardObserverPawn::TraceView(FHitResult& OutHit) const
{
	const FVector TraceStart = Camera->GetComponentLocation();
	const FVector TraceEnd = TraceStart + Camera->GetForwardVector() * MaxTraceDistance;

	FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(ObserverViewTrace), /*bTraceComplex*/ false, this);
	return GetWorld()->LineTraceSingleByChannel(OutHit, TraceStart, TraceEnd, ECC_Visibility, QueryParams);
}

void AForwardObserverPawn::UpdateLookAtInfo()
{
	FHitResult Hit;
	const bool bHasHit = TraceView(Hit);
	OnLookAtUpdated.Broadcast(bHasHit, Hit.ImpactPoint, bHasHit ? Hit.Distance : 0.0f);
}

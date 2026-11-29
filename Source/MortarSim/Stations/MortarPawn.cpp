#include "Stations/MortarPawn.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "InputActionValue.h"
#include "MortarSimGameplayTags.h"
#include "Net/UnrealNetwork.h"
#include "Stations/TrajectoryPreviewComponent.h"
#include "TimerManager.h"

namespace
{
	/** Yaw or pitch changed: the barrel physically moved (a speed change alone does not make the gear sound). */
	bool DidBarrelMove(const FMortarFireSolution& OldSolution, const FMortarFireSolution& NewSolution)
	{
		return !FMath::IsNearlyEqual(OldSolution.YawOffset, NewSolution.YawOffset)
			|| !FMath::IsNearlyEqual(OldSolution.Pitch, NewSolution.Pitch);
	}
}

AMortarPawn::AMortarPawn()
{
	YawPivot = CreateDefaultSubobject<USceneComponent>(TEXT("YawPivot"));
	YawPivot->SetupAttachment(SceneRoot);

	MortarMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MortarMesh"));
	MortarMesh->SetupAttachment(YawPivot);
	MortarMesh->SetGenerateOverlapEvents(false);

	PitchPivot = CreateDefaultSubobject<USceneComponent>(TEXT("PitchPivot"));
	PitchPivot->SetupAttachment(YawPivot);
	PitchPivot->SetRelativeLocation(FVector(0.0f, 0.0f, 100.0f));

	BarrelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BarrelMesh"));
	BarrelMesh->SetupAttachment(PitchPivot);
	BarrelMesh->SetGenerateOverlapEvents(false);
	// The shell spawns at the muzzle; a colliding barrel could stop it on the first frame.
	BarrelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	MuzzlePoint = CreateDefaultSubobject<USceneComponent>(TEXT("MuzzlePoint"));
	MuzzlePoint->SetupAttachment(PitchPivot);
	MuzzlePoint->SetRelativeLocation(FVector(150.0f, 0.0f, 0.0f));

	// First person: the gunner stands at OperatorPoint and turns with the mortar,
	// so the view always looks along the barrel's direction.
	OperatorPoint->SetupAttachment(YawPivot);

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(OperatorPoint);
	// OperatorPoint is the character's capsule centre; the eyes are 64 cm above it (ACharacter's default BaseEyeHeight).
	Camera->SetRelativeLocation(FVector(0.0f, 0.0f, 64.0f));
	Camera->bUsePawnControlRotation = false;

	TrajectoryPreview = CreateDefaultSubobject<UTrajectoryPreviewComponent>(TEXT("TrajectoryPreview"));
	TrajectoryPreview->SetupAttachment(SceneRoot);

	ImpactMarker = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ImpactMarker"));
	ImpactMarker->SetupAttachment(SceneRoot);
	ImpactMarker->SetUsingAbsoluteLocation(true);
	ImpactMarker->SetUsingAbsoluteRotation(true);
	ImpactMarker->SetUsingAbsoluteScale(true);
	ImpactMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ImpactMarker->SetGenerateOverlapEvents(false);
	ImpactMarker->SetCastShadow(false);
	ImpactMarker->SetCanEverAffectNavigation(false);
	ImpactMarker->SetVisibility(false);   // shown only by UpdateTrajectoryPreview, on the operator's machine

	AimSound = CreateDefaultSubobject<UAudioComponent>(TEXT("AimSound"));
	AimSound->SetupAttachment(PitchPivot);
	AimSound->bAutoActivate = false;
}

void AMortarPawn::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION(AMortarPawn, FireSolution, COND_SkipOwner);
}

void AMortarPawn::BeginPlay()
{
	Super::BeginPlay();

	// Make sure the default solution is inside the limits set in the Blueprint.
	FireSolution = ClampFireSolution(FireSolution);
	UpdateAimVisuals();

	// The marker mesh is a 100 cm plane.
	const float MarkerScale = ImpactMarkerDiameter / 100.0f;
	ImpactMarker->SetWorldScale3D(FVector(MarkerScale, MarkerScale, 1.0f));
}

void AMortarPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		EnhancedInput->BindAction(RotateAction, ETriggerEvent::Triggered, this, &AMortarPawn::HandleRotateInput);
		EnhancedInput->BindAction(RotateAction, ETriggerEvent::Completed, this, &AMortarPawn::HandleRotateCompleted);
		EnhancedInput->BindAction(FireAction, ETriggerEvent::Started, this, &AMortarPawn::HandleFireInput);
	}
}

void AMortarPawn::OnLocalControlChanged(bool bIsLocallyControlled)
{
	if (bIsLocallyControlled)
	{
		UpdateTrajectoryPreview();
		OnFireSolutionChanged.Broadcast(FireSolution);
	}
	else
	{
		TrajectoryPreview->HidePath();
		ImpactMarker->SetVisibility(false);
	}
}

// ---------------------------------------------------------------------------
// Input and UI (owning client)
// ---------------------------------------------------------------------------

void AMortarPawn::HandleRotateInput(const FInputActionValue& Value)
{
	const float RotateAxis = Value.Get<float>();

	FMortarFireSolution NewSolution = FireSolution;
	NewSolution.YawOffset += RotateAxis * YawSpeed * GetWorld()->GetDeltaSeconds();
	ChangeFireSolutionLocally(NewSolution);
}

void AMortarPawn::HandleRotateCompleted()
{
	CommitFireSolution();
}

void AMortarPawn::HandleFireInput()
{
	RequestFire();
}

void AMortarPawn::SetLaunchPitch(float NewPitch)
{
	FMortarFireSolution NewSolution = FireSolution;
	NewSolution.Pitch = NewPitch;
	ChangeFireSolutionLocally(NewSolution);
}

void AMortarPawn::SetLaunchSpeed(float NewLaunchSpeed)
{
	FMortarFireSolution NewSolution = FireSolution;
	NewSolution.LaunchSpeed = NewLaunchSpeed;
	ChangeFireSolutionLocally(NewSolution);
}

void AMortarPawn::RequestFire()
{
	ServerFire(FireSolution);
}

void AMortarPawn::CommitFireSolution()
{
	// The listen-server host already is the server.
	if (!HasAuthority())
	{
		ServerCommitFireSolution(FireSolution);
	}
}

void AMortarPawn::ChangeFireSolutionLocally(const FMortarFireSolution& NewSolution)
{
	ApplyFireSolution(NewSolution);

	// The listen-server host already is the server, no RPC needed.
	if (!HasAuthority())
	{
		ServerUpdateFireSolution(FireSolution);
	}
}

// ---------------------------------------------------------------------------
// Server RPCs
// ---------------------------------------------------------------------------

void AMortarPawn::ServerUpdateFireSolution_Implementation(const FMortarFireSolution& NewSolution)
{
	ApplyFireSolution(NewSolution);
}

void AMortarPawn::ServerCommitFireSolution_Implementation(const FMortarFireSolution& FinalSolution)
{
	ApplyFireSolution(FinalSolution);
}

void AMortarPawn::ServerFire_Implementation(const FMortarFireSolution& FinalSolution)
{
	// Clamp again on the server: never trust values coming from a client.
	ApplyFireSolution(FinalSolution);

	// The ability (GA_MortarFire) checks the cooldown and spawns the projectile.
	TryActivateAbilityByTag(MortarSimGameplayTags::Ability_Mortar_Fire);
}

// ---------------------------------------------------------------------------
// Shared
// ---------------------------------------------------------------------------

void AMortarPawn::ApplyFireSolution(const FMortarFireSolution& NewSolution)
{
	const FMortarFireSolution OldSolution = FireSolution;
	FireSolution = ClampFireSolution(NewSolution);

	if (DidBarrelMove(OldSolution, FireSolution))
	{
		PlayAimSound();
	}
	UpdateAimVisuals();
	UpdateTrajectoryPreview();
	OnFireSolutionChanged.Broadcast(FireSolution);
}

FMortarFireSolution AMortarPawn::ClampFireSolution(const FMortarFireSolution& Solution) const
{
	FMortarFireSolution ClampedSolution = Solution;

	ClampedSolution.YawOffset = FMath::Clamp(ClampedSolution.YawOffset, -MaxYawOffset, MaxYawOffset);
	ClampedSolution.Pitch = FMath::Clamp(ClampedSolution.Pitch, MinPitch, MaxPitch);
	ClampedSolution.LaunchSpeed = FMath::Clamp(ClampedSolution.LaunchSpeed, MinLaunchSpeed, MaxLaunchSpeed);

	return ClampedSolution;
}

void AMortarPawn::OnRep_FireSolution(const FMortarFireSolution& OldSolution)
{
	if (DidBarrelMove(OldSolution, FireSolution))
	{
		PlayAimSound();
	}

	// Other players: turn the barrel to the operator's aim.
	UpdateAimVisuals();
	OnFireSolutionChanged.Broadcast(FireSolution);
}

void AMortarPawn::UpdateAimVisuals()
{
	YawPivot->SetRelativeRotation(FRotator(0.0f, FireSolution.YawOffset, 0.0f));
	PitchPivot->SetRelativeRotation(FRotator(FireSolution.Pitch, 0.0f, 0.0f));
}

void AMortarPawn::UpdateTrajectoryPreview()
{
	// Only the player using the mortar sees the preview.
	if (!IsLocallyControlled())
	{
		return;
	}

	FHitResult Impact;
	const bool bHits = TrajectoryPreview->ShowPath(GetMuzzleLocation(), GetLaunchVelocity(), this, Impact);
	ImpactMarker->SetVisibility(bHits);
	if (bHits)
	{
		// Lie flat on the surface that is hit (slopes too), lifted 5 cm so it does not flicker into the ground.
		ImpactMarker->SetWorldLocationAndRotation(Impact.ImpactPoint + Impact.ImpactNormal * 5.0f,
			FRotationMatrix::MakeFromZ(Impact.ImpactNormal).Rotator());
	}
}

FVector AMortarPawn::GetMuzzleLocation() const
{
	return MuzzlePoint->GetComponentLocation();
}

FVector AMortarPawn::GetLaunchVelocity() const
{
	// MuzzlePoint sits on PitchPivot (pitch) which sits on YawPivot (yaw),
	// so its forward vector already points along the barrel.
	return MuzzlePoint->GetForwardVector() * FireSolution.LaunchSpeed;
}

void AMortarPawn::PlayAimSound()
{
	if (GetNetMode() == NM_DedicatedServer || !AimSound->Sound)
	{
		return;
	}

	if (AimSound->IsPlaying())
	{
		AimSound->AdjustVolume(AimSoundFadeTime, 1.0f);   // also cancels a fade-out that already started
	}
	else
	{
		AimSound->FadeIn(AimSoundFadeTime);
	}

	// Restarted on every move, so it only fires once the barrel has been still for AimSoundStopDelay.
	GetWorldTimerManager().SetTimer(AimSoundStopTimer, this, &AMortarPawn::StopAimSound, AimSoundStopDelay, /*bLoop*/ false);
}

void AMortarPawn::StopAimSound()
{
	AimSound->FadeOut(AimSoundFadeTime, 0.0f);
}

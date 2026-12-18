#include "NannestadCharacter.h"

#include "NweWorldBootstrap.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/SpringArmComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogNannestadCharacter, Log, All);

ANannestadCharacter::ANannestadCharacter()
{
    PrimaryActorTick.bCanEverTick = false;
    GetCapsuleComponent()->InitCapsuleSize(42.0f, 94.0f);

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bOrientRotationToMovement = true;
    Movement->RotationRate = FRotator(0.0, 500.0, 0.0);
    Movement->JumpZVelocity = 500.0f;
    Movement->AirControl = 0.25f;
    Movement->MaxWalkSpeed = 360.0f;
    Movement->BrakingDecelerationWalking = 1800.0f;

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(RootComponent);
    CameraBoom->TargetArmLength = 450.0f;
    CameraBoom->SocketOffset = FVector(0.0, 55.0, 75.0);
    CameraBoom->bUsePawnControlRotation = true;
    CameraBoom->bEnableCameraLag = true;
    CameraBoom->CameraLagSpeed = 10.0f;

    FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
    FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
    FollowCamera->bUsePawnControlRotation = false;

    HumanMesh = TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(
        TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple.SKM_Quinn_Simple")));
    HumanAnimationBlueprint = TSoftClassPtr<UAnimInstance>(FSoftObjectPath(
        TEXT("/Game/Characters/Mannequins/Animations/ABP_Quinn.ABP_Quinn_C")));
}

void ANannestadCharacter::BeginPlay()
{
    Super::BeginPlay();

    USkeletalMesh* LoadedMesh = HumanMesh.LoadSynchronous();
    UClass* LoadedAnimationClass = HumanAnimationBlueprint.LoadSynchronous();
    if (!LoadedMesh || !LoadedAnimationClass)
    {
        UE_LOG(
            LogNannestadCharacter,
            Error,
            TEXT("Human character assets are missing. Add Epic's Third Person feature content; the game will not pretend the capsule is a human."));
        return;
    }

    USkeletalMeshComponent* CharacterMesh = GetMesh();
    CharacterMesh->SetSkeletalMesh(LoadedMesh);
    CharacterMesh->SetAnimInstanceClass(LoadedAnimationClass);
    CharacterMesh->SetRelativeLocation(FVector(0.0, 0.0, -94.0));
    CharacterMesh->SetRelativeRotation(FRotator(0.0, -90.0, 0.0));
    CharacterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ANannestadCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    check(PlayerInputComponent);
    PlayerInputComponent->BindAxis(TEXT("MoveForward"), this, &ANannestadCharacter::MoveForward);
    PlayerInputComponent->BindAxis(TEXT("MoveRight"), this, &ANannestadCharacter::MoveRight);
    PlayerInputComponent->BindAxis(TEXT("Turn"), this, &ANannestadCharacter::TurnAtRate);
    PlayerInputComponent->BindAxis(TEXT("LookUp"), this, &ANannestadCharacter::LookUpAtRate);
    PlayerInputComponent->BindAction(TEXT("Fly"), IE_Pressed, this, &ANannestadCharacter::Fly);
    PlayerInputComponent->BindAction(TEXT("Drive"), IE_Pressed, this, &ANannestadCharacter::Drive);
    PlayerInputComponent->BindAction(TEXT("Walk"), IE_Pressed, this, &ANannestadCharacter::Walk);
    PlayerInputComponent->BindAxis(TEXT("Altitude"), this, &ANannestadCharacter::Altitude);
    PlayerInputComponent->BindAction(TEXT("Jump"), IE_Pressed, this, &ANannestadCharacter::JumpOrBrake);
    PlayerInputComponent->BindAction(TEXT("Jump"), IE_Released, this, &ANannestadCharacter::ReleaseJumpOrBrake);
}

void ANannestadCharacter::Walk()
{
    Travel = ETravel::Foot;
    bBrake = false;
    GetMesh()->SetVisibility(true);
    CameraBoom->TargetArmLength = 450.f;
    CameraBoom->SocketOffset = FVector(0, 55, 75);
    CameraBoom->bEnableCameraLag = true;
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->StopMovementImmediately();
    Movement->MaxWalkSpeed = 360.f;
    Movement->MaxAcceleration = 2048.f;
    Movement->GroundFriction = 8.f;
    Movement->BrakingDecelerationWalking = 1800.f;
    Movement->SetMovementMode(MOVE_Falling);
}

void ANannestadCharacter::Fly()
{
    Walk();
    Travel = ETravel::Drone;
    GetMesh()->SetVisibility(false);
    CameraBoom->TargetArmLength = 0.f;
    CameraBoom->SocketOffset = FVector::ZeroVector;
    GetCharacterMovement()->MaxFlySpeed = 1800.f;
    GetCharacterMovement()->BrakingDecelerationFlying = 2400.f;
    GetCharacterMovement()->SetMovementMode(MOVE_Flying);
}

void ANannestadCharacter::Drive()
{
    if (!Controller) return;
    auto* WorldActor = Cast<ANweWorldBootstrap>(
        UGameplayStatics::GetActorOfClass(this, ANweWorldBootstrap::StaticClass()));
    FVector Position;
    double Yaw = 0;
    if (!WorldActor || !WorldActor->NearestDriveStart(GetActorLocation(), Position, Yaw))
    {
        UE_LOG(LogNannestadCharacter, Warning, TEXT("Driving needs a world package with district road samples."));
        return;
    }
    if (FMath::Abs(FMath::FindDeltaAngleDegrees(Controller->GetControlRotation().Yaw, Yaw)) > 90.) Yaw += 180.;
    if (!TeleportTo(Position, FRotator(0, Yaw, 0))) return;
    Walk();
    Travel = ETravel::Driver;
    Controller->SetControlRotation(FRotator(0, Yaw, 0));
    GetMesh()->SetVisibility(false);
    CameraBoom->TargetArmLength = 0.f;
    CameraBoom->SocketOffset = FVector(0, 0, 40);
    CameraBoom->bEnableCameraLag = false;
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->MaxAcceleration = 530.f;
    Movement->GroundFriction = 6.f;
    Movement->BrakingDecelerationWalking = 120.f;
}

void ANannestadCharacter::Altitude(float Value)
{
    if (Travel == ETravel::Drone) AddMovementInput(FVector::UpVector, Value);
}

void ANannestadCharacter::JumpOrBrake()
{
    if (Travel == ETravel::Foot) Jump();
    if (Travel == ETravel::Driver) bBrake = true;
}

void ANannestadCharacter::ReleaseJumpOrBrake()
{
    bBrake = false;
    StopJumping();
}

void ANannestadCharacter::MoveForward(const float Value)
{
    if (Travel == ETravel::Driver)
    {
        UCharacterMovementComponent* Movement = GetCharacterMovement();
        Movement->MaxWalkSpeed = Value < 0 ? 500.f : 2300.f;
        Movement->BrakingDecelerationWalking = bBrake ? 1450.f : 120.f;
        if (bBrake) return;
    }
    if (Controller && !FMath::IsNearlyZero(Value))
    {
        const FRotator Rotation(0.0, Controller->GetControlRotation().Yaw, 0.0);
        AddMovementInput(FRotationMatrix(Rotation).GetUnitAxis(EAxis::X), Value);
    }
}

void ANannestadCharacter::MoveRight(const float Value)
{
    if (Controller && Travel == ETravel::Driver)
    {
        FRotator View = Controller->GetControlRotation();
        const double Speed = FVector::DotProduct(GetVelocity(), FRotator(0., View.Yaw, 0.).Vector());
        const double Steering = Value * .53 / (1. + FMath::Abs(Speed) * .00064);
        View.Yaw += FMath::RadiansToDegrees(Speed * FMath::Tan(Steering) / 270.) * GetWorld()->GetDeltaSeconds();
        Controller->SetControlRotation(View);
        return;
    }
    if (Controller && !FMath::IsNearlyZero(Value))
    {
        const FRotator Rotation(0.0, Controller->GetControlRotation().Yaw, 0.0);
        AddMovementInput(FRotationMatrix(Rotation).GetUnitAxis(EAxis::Y), Value);
    }
}

void ANannestadCharacter::TurnAtRate(const float Value)
{
    if (Travel != ETravel::Driver) AddControllerYawInput(Value);
}

void ANannestadCharacter::LookUpAtRate(const float Value)
{
    AddControllerPitchInput(Value);
}

// GripSceneMembers.h -- the members GripScene.cpp uses, as declared on the grip test bench's game mode (AGripTestGameMode).
// Copy what you need onto your own game mode, pawn or component; the stage helpers (SpawnMesh, BuildStage, DumpPose) belong to
// the bench. Names match GripScene.cpp.
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GripHand.h"
#include "ArmLimits.h"
#include "GripTestGameMode.generated.h"

class USkeletalMeshComponent; class UStaticMeshComponent; class UStaticMesh; class UMaterialInterface;
class UAnimSequence; class UControlRigComponent; class ACameraActor; class AStaticMeshActor;

// The grip test bench: the skill's GripScene.cpp (unchanged) plus the stage it assumes (lights, floor, cameras), timed
// screenshots (-shots=t,t -shottag=x) and a timed quit (-quitat=s).
UCLASS()
class AGripTestGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AGripTestGameMode();
	virtual void StartPlay() override;
	virtual void Tick(float Dt) override;

	// ---- stage (the bench's own stage code)
	AStaticMeshActor* SpawnMesh(UStaticMesh* Mesh, const FVector& Loc, const FRotator& Rot, const FVector& Scale, UMaterialInterface* Mat, bool bShadow);
	void BuildStage(const FVector& CamLoc, const FVector& Aim, float Fov);
	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	float T = 0.f;
	float QuitAt = 8.f;
	bool bDone = false;
	TArray<float> Shots; FString ShotTag = TEXT("lab"); int32 NextShot = 0;
	// -posedump=<name>: every 2nd frame, the visible character's bones and the ball in world space (Saved/Poses/<name>.txt),
	// rebuilt into an animated GLB by Tools/blender/poses_to_glb.py so the grip can be looked at in any 3D viewer
	FString PoseDump; FArchive* PoseFile = nullptr; int32 PoseFrame = 0;
	void DumpPose();

	// ---- the grip scene (GripScene.cpp, from the skill)
	void GripFrame(float t, FVector& O, FVector& L, FVector& P, FVector& F) const;
	FTransform HandFromGrip(const FVector& O, const FVector& L, const FVector& P, const FVector& F) const;
	void BuildGrip();
	void TickGrip(float Dt);
	FString GripMode;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> GSK;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> GSrc;
	UPROPERTY() TObjectPtr<UControlRigComponent> GCR;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> GBall;
	UPROPERTY() TObjectPtr<UAnimSequence> GStand;
	UPROPERTY() TObjectPtr<UAnimSequence> GStandGrip;
	UPROPERTY() TObjectPtr<ACameraActor> GCamWide;
	UPROPERTY() TObjectPtr<ACameraActor> GCamClose;
	FVector GMcpLocal = FVector::ZeroVector;
	FQuat GHandLocal = FQuat::Identity;        // the hand bone's measured thumb-side / palm / finger axes (GripScene.cpp)
	FQuat MeasureHandFrame() const;
	FGripHand GHand;                            // measured hand: closes fingers until they touch (GripHand.cpp)
	TMap<FName, float> GRadii;                  // measured thickness per bone, cm (RawAssets/radii.txt)
	TMap<FName, TArray<FVector>> GSkin;         // measured finger skin points per bone (radii.txt "skin" lines)
	float GHoldA[5][3] = {};                    // the fixed hold, once the ball is up
	bool bHoldFixed = false;
	FVector GTgt[5][4];                         // the hand-local finger targets sent this frame (debug: IK miss)
	float GAttachT = 0.f, GPalmPen = 0.f, GArmMin = 1e9f, GTouchSum = 0.f, GThumbSum = 0.f;
	// the arm: body frame, arm-vs-torso clearance, the collision-aware pole (GripScene.cpp), and the lift over the table
	void BodyFrame(FVector& Pv, FVector& Nk, FVector& Up, FVector& Fw, FVector& Rt) const;
	float TorsoClearance(const FVector& Ua, const FVector& Fa, const FVector& Hd, const TCHAR** Where) const;
	FVector ElbowFor(const FVector& W, float Ang, bool bLeft = false, const FVector* SOver = nullptr) const;   // the elbow on its circle, swung Ang deg from the natural
	FVector ArmPole(const FVector& W, float Dt, const FQuat* HandQ = nullptr, bool bLeft = false);
	// the hand goal kept inside what a forearm and wrist can do (ArmLimits.h), turned about PivotLocal (hand frame: the grip
	// point, so the fingers stay on the object while the wrist moves); also sets the pole
	FTransform LimitHand(FTransform HT, const FVector& PivotLocal, float Dt, bool bLeft = false);
	bool bPole0L = false; float GPoleAngL = 0.f, GPoleVelL = 0.f; FVector GElbowL = FVector::ZeroVector;
	// the spine, neck and head (the rig's body FK controls): a torso turn and a head that looks at LookAt
	void BodyPose(float TorsoYaw, const FVector* LookAt, float Dt);
	bool bBody0 = false; FVector GHeadFwdLocal = FVector(1, 0, 0), GEyeLocal = FVector::ZeroVector; float GLookYaw = 0.f, GLookPitch = 0.f;
	bool bBodyRig = false;                      // the rig has the body controls (rebuilt rig)
	float ArmCost(const FVector& W, const FQuat& Q, bool bLeft, FArmAngles* OutA = nullptr, float* OutAng = nullptr, const FVector* SOver = nullptr) const;
	void ChooseClavicle(const FVector& W, const FQuat& Q, bool bLeft);
	FVector2D GClav[2] = { FVector2D(0, 0), FVector2D(0, 0) }, GClavWant[2] = { FVector2D(0, 0), FVector2D(0, 0) };   // [right, left]: (forward, up) deg
	float GTorsoYawNow = 0.f; FQuat GBatAdj = FQuat::Identity; float GWrapR = 0.f, GWrapL = 0.f;
	float BatTorsoYaw(float t) const;
	float GBatRoll = 0.f; bool bBatRoll0 = false; FVector GBatMid0 = FVector::ZeroVector;
	FQuat RingFacing() const;
	float ShoulderEffort(const FVector& S, const FVector& E) const;
	bool bCardTurn = false; float GCardTurn = 0.f, GCardSign = 1.f;
	float GJointOver = 0.f, GJointOverL = 0.f, GPronMin = 1e9f, GPronMax = -1e9f, GFlexMax = 0.f, GDevMax = 0.f;
	float GReachShort = 0.f;
	int32 GJointOverFrames = 0; FString GJointWorst = TEXT("-");
	bool bPole0 = false; float GPoleAng = 0.f, GPoleVel = 0.f, GLift = 0.f;
	float GLastA[5][3] = {};                    // the fingers' last closing angles (for the lift over the table)
	FVector GElbow = FVector::ZeroVector;       // where ArmPole put the elbow this frame (for the wrist limit)
	float GWristClamp = 0.f, GIdleArmMin = 1e9f;
	FString GObj = TEXT("ball");                // -object=ball|box|card (test bench)
	float GHook[3] = { 30.f, 70.f, 35.f };      // the index hooked for a lateral pinch (card), deg closed
	// -object=ring: a designed tip pinch (index pad set, thumb pad solved to face it), the ring box, a first-person camera
	// WantLine (hand frame): the way the pinch line (index pad to thumb pad) should run, e.g. the palm's normal for a thumb that
	// comes up UNDER a card while the palm stays down; null = any (a tip pinch in front of the palm)
	bool DesignPinch(float Gap, float AI[3], float AT[3], float& Sw, FVector& Mid, FVector& Line, const FVector* WantLine = nullptr) const;
	float GPinchI[3] = {}, GPinchT[3] = {}, GPinchSw = 0.f, GOpenI[3] = {}, GOpenT[3] = {}, GOpenSw = 0.f, GThumbSw = 0.f;
	FVector GPinchMid = FVector::ZeroVector, GPinchLine = FVector(1, 0, 0), GRingRest = FVector::ZeroVector, GLook = FVector::ZeroVector;
	bool bPinch = false; float GRingSign = 1.f, GBestSign = 1.f;
	FTransform GLastHT;
	int32 GLastTouch = 0; bool GLastPinchTouch = false;     // last frame's contact (attach at contact)
	bool GLastThumbTouch = false;
	// -object=slide: the card picked up the way people do (press, slide to the edge, thumb under, lift)
	void TickSlide(float t, float Dt, const FTransform& Hand, const FTransform& HandAnim);
	bool bSlide0 = false, bThumbUnder = false, bCardPinch = false;
	// -object=bat: both hands on a bat through a swing
	void TickBat(float t, float Dt, const FTransform& Hand, const FTransform& HandAnim);
	FGripHand GHandL;
	UPROPERTY() TObjectPtr<UAnimSequence> GSwing;
	FTransform GRightInBat, GLeftInBat, GLastHTL, GLastHTR;
	float GBatReachR = 0.f;
	float GBatR[5][3] = {}, GBatL[5][3] = {}, GBatPenL = 0.f, GBatSlipMax = 0.f;
	int32 GBatTouchL = 0, GBatFrames = 0;
	bool bBat0 = false, bSwung = false, bBatDone = false;
	float GPressI[3] = {}, GPressM[3] = {}, GThumbUnder[3] = {}, GThumbUnderSw = 0.f;
	FVector GPressMid = FVector::ZeroVector, GSlideLift0 = FVector::ZeroVector;
	mutable float GPinchRoll = 0.f;             // the hand's chosen turn about the pinch line, last frame (deg)
	UPROPERTY() TObjectPtr<ACameraActor> GCamFP;
	float GFPDistMin = 1e9f, GFPArmAngMin = 180.f;
	int32 GFPHidden = 0, GFPFrames = 0;
	float EyeLineClear(const FVector& Eye, const FVector& Obj, const FTransform& Hand, const float A[5][3], float Swing) const;
	FVector GHalf = FVector(3.6f);
	FGripShape ObjShape(const FTransform& HandFrame) const;
	float ObjExtent(const FVector& Dir) const;
	FTransform GHand0, GBallRelHand;
	FVector GTip0[32];
	bool bGrip0 = false, bClosed = false, bGripTips0 = false, bAttached = false, bCut = false;
	int32 GN = 0, GPenFrames = 0, GDispFrames = 0;
	float GPopCm = 0.f, GTablePen = 0.f, GPenMax = 0.f, GPenSum = 0.f, GGapSum = 0.f, GSeamErrSum = 0.f;
};

#include "FCIglooGrammar.h"

#include "PCGContext.h"
#include "PCGPin.h"
#include "Data/PCGBasePointData.h"
#include "Data/PCGSpatialData.h"

DEFINE_LOG_CATEGORY_STATIC(LogFCPCG, Log, All);

FPCGElementPtr UFCIglooGrammarSettings::CreateElement() const
{
	return MakeShared<FFCIglooGrammarElement>();
}

namespace
{
	struct FBlockOut
	{
		TArray<FTransform> Xf;
		TArray<int32> Seeds;
		void Add(const FVector& Pos, const FVector& AxisX, const FVector& AxisZ, const FVector& Scale, int32 Seed)
		{
			const FRotator Rot = FRotationMatrix::MakeFromXZ(AxisX, AxisZ).Rotator();
			Xf.Add(FTransform(Rot, Pos, Scale));
			Seeds.Add(Seed);
		}
	};

	int32 HashSeed(int32 A, int32 B, int32 C)
	{
		uint32 H = 2166136261u;
		for (int32 V : {A, B, C})
		{
			H ^= static_cast<uint32>(V) + 0x9e3779b9u + (H << 6) + (H >> 2);
			H *= 16777619u;
		}
		return static_cast<int32>(H & 0x7fffffff);
	}

	float Rand01(int32 Seed)
	{
		return FRandomStream(Seed).FRand();
	}

	float WrapAngle(float A)
	{
		while (A > UE_PI) { A -= 2.f * UE_PI; }
		while (A < -UE_PI) { A += 2.f * UE_PI; }
		return A;
	}
}

bool FFCIglooGrammarElement::ExecuteInternal(FPCGContext* Context) const
{
	const UFCIglooGrammarSettings* S = Context->GetInputSettings<UFCIglooGrammarSettings>();
	check(S);

	const float BL = S->BlockLength, BD = S->BlockDepth, BH = S->BlockHeight;
	FBlockOut Out;

	const TArray<FPCGTaggedData> Inputs = Context->InputData.GetInputsByPin(PCGPinConstants::DefaultInputLabel);
	int32 IglooIndex = 0;
	for (const FPCGTaggedData& Input : Inputs)
	{
		const UPCGSpatialData* Spatial = Cast<UPCGSpatialData>(Input.Data);
		const UPCGBasePointData* Points = Spatial ? Spatial->ToBasePointData(Context) : nullptr;
		if (!Points)
		{
			continue;
		}
		const FConstPCGPointValueRanges R(Points);
		for (int32 P = 0; P < Points->GetNumPoints(); ++P, ++IglooIndex)
		{
			const FTransform& T = R.TransformRange[P];
			const FVector C = T.GetLocation();
			const float R0 = T.GetScale3D().X * 100.f;
			const float DoorYaw = FMath::DegreesToRadians(T.Rotator().Yaw);
			const float H = R0 * S->DomeAspect;
			const float Spiral = Rand01(HashSeed(IglooIndex, 99, 1)) * 2.f * UE_PI;

			// ---- dome courses: walk the elliptical profile r = R0 cos(th), z = H sin(th) by arc length, so every course
			//      sits exactly on the one below; blocks stand on the profile tangent and hang outward by half a depth
			int32 Course = 0;
			float Th = 0.f, LastR = R0, LastZ = 0.f;
			auto Prof = [&](float A, float& Rr, float& Zz, FVector2D& Tan, FVector2D& Nor)
			{
				Rr = R0 * FMath::Cos(A); Zz = H * FMath::Sin(A);
				Tan = FVector2D(-R0 * FMath::Sin(A), H * FMath::Cos(A)).GetSafeNormal();   // (dr, dz) going up
				Nor = FVector2D(Tan.Y, -Tan.X);                                             // outward (r, z)
			};
			for (; Course < 60; ++Course)
			{
				// advance Th by one block height of arc length (small steps)
				const float Th0 = Th;
				float Len = 0.f, A = Th;
				while (Len < BH * 0.985f && A < UE_HALF_PI)
				{
					const float Da = 0.004f;
					const FVector2D P0(R0 * FMath::Cos(A), H * FMath::Sin(A)), P1(R0 * FMath::Cos(A + Da), H * FMath::Sin(A + Da));
					Len += FVector2D::Distance(P0, P1); A += Da;
				}
				const float Th1 = A, ThM = 0.5f * (Th0 + Th1);
				float Rm, Zm; FVector2D Tn, Nr;
				Prof(ThM, Rm, Zm, Tn, Nr);
				if (Rm < BL * 0.32f || Th1 >= UE_HALF_PI - 0.01f) { break; }
				Th = Th1; LastR = Rm; LastZ = Zm;
				const float Rc = Rm + Nr.X * BD * 0.5f, Zc = Zm + Nr.Y * BD * 0.5f;
				const int32 N = FMath::Max(4, FMath::RoundToInt(2.f * UE_PI * Rc / (BL * 0.98f)));
				const float Step = 2.f * UE_PI / N;
				const float Off = Spiral + (Course % 2) * 0.5f * Step + Course * 0.09f;
				const float ScaleX = (2.f * UE_PI * (Rc + BD * 0.25f) / N) / BL * 1.06f;   // outer face closes the joints
				for (int32 K = 0; K < N; ++K)
				{
					const float Ang = Off + K * Step;
					if (Course < S->DoorCourses && FMath::Abs(WrapAngle(Ang - DoorYaw)) < FMath::DegreesToRadians(S->DoorHalfAngleDeg) + Step * 0.5f)
					{
						continue;
					}
					const FVector Out2D(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
					const FVector Tangent(-FMath::Sin(Ang), FMath::Cos(Ang), 0.f);
					const FVector Up = (Out2D * Tn.X + FVector::UpVector * Tn.Y).GetSafeNormal();
					const int32 Seed = HashSeed(IglooIndex, Course, K);
					Out.Add(C + Out2D * Rc + FVector(0, 0, Zc), Tangent, Up, FVector(ScaleX, 1.f, 1.04f), Seed);
				}
			}
			// ---- cap: one key block plus a crossed one, sized to the last small ring
			const float CapSpan = 2.f * LastR + BD;
			Out.Add(C + FVector(0, 0, H + BD * 0.15f), FVector(1, 0, 0), FVector::UpVector, FVector(CapSpan / BL, CapSpan / BD * 0.62f, 0.7f), HashSeed(IglooIndex, 77, 0));
			Out.Add(C + FVector(0, 0, H + BD * 0.15f - 2.f), FVector(0, 1, 0), FVector::UpVector, FVector(CapSpan / BL, CapSpan / BD * 0.62f, 0.66f), HashSeed(IglooIndex, 77, 1));

			// ---- entrance tunnel: two walls of two courses and a roof of cross blocks
			const FVector D(FMath::Cos(DoorYaw), FMath::Sin(DoorYaw), 0.f);
			const FVector Side(-D.Y, D.X, 0.f);
			const float Start = R0 + BD * 0.2f;
			const int32 M = FMath::CeilToInt(S->TunnelLength / BL);
			for (int32 Row = 0; Row < M; ++Row)
			{
				const float Along = Start + (Row + 0.5f) * S->TunnelLength / M;
				for (int32 Sd = -1; Sd <= 1; Sd += 2)
				{
					for (int32 Cs = 0; Cs < 2; ++Cs)
					{
						const int32 Seed = HashSeed(IglooIndex, 200 + Row, Sd * 10 + Cs);
						const FVector Up = (FVector::UpVector * FMath::Cos(0.12f) - Side * Sd * FMath::Sin(0.12f)).GetSafeNormal();
						Out.Add(C + D * Along + Side * Sd * (S->TunnelHalfWidth + BD * 0.5f) + FVector(0, 0, Cs * BH * 0.97f + BH * 0.5f),
							D, Up, FVector(S->TunnelLength / M / BL * 1.02f, 1.f, 1.f), Seed);
					}
				}
			}
			const int32 RoofN = FMath::CeilToInt(S->TunnelLength / (BD * 0.98f));
			for (int32 Rr = 0; Rr < RoofN; ++Rr)
			{
				const float Along = Start + (Rr + 0.5f) * S->TunnelLength / RoofN;
				const int32 Seed = HashSeed(IglooIndex, 300 + Rr, 0);
				Out.Add(C + D * Along + FVector(0, 0, 2.f * BH * 0.97f + BH * 0.4f), Side, FVector::UpVector,
					FVector((2.f * S->TunnelHalfWidth + 2.f * BD) / BL, 1.f, 0.85f), Seed);
			}
		}
	}

	// ---- wind wall: an arc of loose courses with a ragged top
	if (S->WallRadius > 1.f)
	{
		const float A0 = FMath::DegreesToRadians(S->WallFromDeg), A1 = FMath::DegreesToRadians(S->WallToDeg);
		const int32 N = FMath::Max(3, FMath::RoundToInt((A1 - A0) * S->WallRadius / (BL * 0.98f)));
		for (int32 Cs = 0; Cs < S->WallCourses; ++Cs)
		{
			for (int32 K = 0; K < N; ++K)
			{
				const int32 Seed = HashSeed(500, Cs, K);
				if (Cs == S->WallCourses - 1 && Rand01(Seed) < 0.35f) { continue; }
				const float U = (K + 0.5f + (Cs % 2) * 0.5f) / N;
				if (U > 1.f) { continue; }
				const float A = FMath::Lerp(A0, A1, U);
				float G = S->WallCentre.Z;
				if (S->WallGround.Num() > 1)
				{
					const float F = U * (S->WallGround.Num() - 1);
					const int32 I0 = FMath::FloorToInt(F);
					G = FMath::Lerp(S->WallGround[I0], S->WallGround[FMath::Min(I0 + 1, S->WallGround.Num() - 1)], F - I0);
				}
				const FVector Out2D(FMath::Cos(A), FMath::Sin(A), 0.f);
				const FVector Tangent(-FMath::Sin(A), FMath::Cos(A), 0.f);
				const float Yj = (Rand01(Seed + 3) - 0.5f) * 0.06f;
				const FVector TangentJ = (Tangent + Out2D * Yj).GetSafeNormal();
				const FVector Up = (FVector::UpVector * FMath::Cos(0.05f) - Out2D * FMath::Sin(0.05f)).GetSafeNormal();
				Out.Add(FVector(S->WallCentre.X, S->WallCentre.Y, G) + Out2D * S->WallRadius + FVector(0, 0, Cs * BH * 0.97f + BH * 0.45f),
					TangentJ, Up, FVector(((A1 - A0) * S->WallRadius / N) / BL * 1.02f, 1.f, 1.f), Seed);
			}
		}
	}

	UPCGBasePointData* OutPoints = FPCGContext::NewPointData_AnyThread(Context);
	OutPoints->SetNumPoints(Out.Xf.Num(), /*bInitializeValues=*/true);
	OutPoints->AllocateProperties(EPCGPointNativeProperties::Transform | EPCGPointNativeProperties::Seed);
	{
		FPCGPointValueRanges W(OutPoints, /*bAllocate=*/false);
		for (int32 I = 0; I < Out.Xf.Num(); ++I)
		{
			W.TransformRange[I] = Out.Xf[I];
			W.SeedRange[I] = Out.Seeds[I];
		}
	}
	FPCGTaggedData& Tagged = Context->OutputData.TaggedData.Emplace_GetRef();
	Tagged.Data = OutPoints;
	Tagged.Pin = PCGPinConstants::DefaultOutputLabel;
	UE_LOG(LogFCPCG, Log, TEXT("FC_EVENT igloo grammar: igloos=%d blocks=%d"), IglooIndex, Out.Xf.Num());
	return true;
}

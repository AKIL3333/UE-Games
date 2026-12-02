// ArmLimits.cpp -- see ArmLimits.h.
#include "ArmLimits.h"

namespace
{
	FQuat Frame(const FVector& X, const FVector& Y, const FVector& Z) { return FQuat(FMatrix(X, Y, Z, FVector::ZeroVector)).GetNormalized(); }

	// The forearm's neutral frame and the hand's offset from it, split into the forearm's rotation (about the forearm's axis,
	// applied first) and the wrist's bend (applied after it, in the turned frame): Q = F0 * Twist * Swing * G^-1.
	// F0: X = the neutral thumb side (square to the forearm, on the side away from the elbow's bend), Y = along the forearm.
	// G:  X = the hand's thumb side, Y = along the fingers (both in the hand bone's frame).
	struct FSplit { FQuat F0, G, Tw, Sw; float Phi = 0.f; };
	FSplit Split(const FVector& S, const FVector& E, const FVector& W, const FQuat& Q, const FVector& Thumb, const FVector& Along)
	{
		FSplit R;
		const FVector f = (W - E).GetSafeNormal();
		FVector n = FVector::CrossProduct(E - S, W - E);
		if (n.SizeSquared() < 1e-4f)                       // a straight arm: any square direction will do (the pole keeps it bent)
			n = FVector::CrossProduct(f, FMath::Abs(f.Z) < 0.9f ? FVector::UpVector : FVector::ForwardVector);
		n.Normalize();
		const FVector T0 = FVector::CrossProduct(n, f).GetSafeNormal();
		R.F0 = Frame(T0, f, FVector::CrossProduct(T0, f));
		const FVector Al = Along.GetSafeNormal(), Th = (Thumb - FVector::DotProduct(Thumb, Al) * Al).GetSafeNormal();
		R.G = Frame(Th, Al, FVector::CrossProduct(Th, Al));
		const FQuat D = (R.F0.Inverse() * Q * R.G).GetNormalized();
		// D = Tw * Sw: split the inverse the usual way (swing * twist) and invert both parts
		const FQuat Di = D.Inverse();
		FQuat Tp(0.f, Di.Y, 0.f, Di.W);
		if (Tp.SizeSquared() < 1e-8f) Tp = FQuat::Identity; else Tp.Normalize();
		const FQuat Sp = Di * Tp.Inverse();
		R.Tw = Tp.Inverse(); R.Sw = Sp.Inverse();
		R.Phi = FMath::RadiansToDegrees(2.f * FMath::Atan2(R.Tw.Y, R.Tw.W));
		R.Phi = FMath::UnwindDegrees(R.Phi);
		return R;
	}
}

namespace ArmLimits
{
	FArmAngles Measure(const FVector& S, const FVector& E, const FVector& W, const FQuat& Q, const FVector& Thumb, const FVector& Along,
		float Side, const FVector& Fw, const FArmRanges& Rg)
	{
		FArmAngles A;
		const FSplit Sp = Split(S, E, W, Q, Thumb, Along);
		// a positive turn about the forearm takes the neutral thumb side toward the palm's neutral side (the body's midline on
		// a right arm): pronation on the right, supination on the left
		A.Pron = Side * Sp.Phi;
		const FVector a = Sp.Sw.RotateVector(FVector(0, 1, 0));
		const FVector PalmL(0.f, 0.f, -Side);                // the palm in the hand's (X thumb, Y along) frame
		A.Flex = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(a, PalmL), a.Y));
		A.Dev = FMath::RadiansToDegrees(FMath::Atan2(a.X, a.Y));
		const FVector u = (E - S).GetSafeNormal(), f = (W - E).GetSafeNormal();
		A.Elbow = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(u, f), -1.f, 1.f)));
		A.ShoulderBack = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-FVector::DotProduct(u, Fw), -1.f, 1.f)));
		auto Ex = [&](float V, const TCHAR* N) { if (V > A.Over) { A.Over = V; A.Worst = N; } };
		Ex(A.Pron - Rg.Pron, TEXT("pronation")); Ex(-A.Pron - Rg.Sup, TEXT("supination"));
		Ex(A.Flex - Rg.Flex, TEXT("wrist flexion")); Ex(-A.Flex - Rg.Ext, TEXT("wrist extension"));
		Ex(A.Dev - Rg.Radial, TEXT("radial deviation")); Ex(-A.Dev - Rg.Ulnar, TEXT("ulnar deviation"));
		Ex(A.Elbow - Rg.Elbow, TEXT("elbow")); Ex(A.ShoulderBack - Rg.ShoulderBack, TEXT("shoulder extension"));
		return A;
	}

	FQuat Clamp(const FVector& S, const FVector& E, const FVector& W, const FQuat& Q, const FVector& Thumb, const FVector& Along,
		float Side, const FArmRanges& Rg)
	{
		const FSplit Sp = Split(S, E, W, Q, Thumb, Along);
		const float Pron = FMath::Clamp(Side * Sp.Phi, -Rg.Sup, Rg.Pron);
		const FQuat Tw(FVector(0, 1, 0), FMath::DegreesToRadians(Side * Pron));
		const FVector a = Sp.Sw.RotateVector(FVector(0, 1, 0));
		const FVector PalmL(0.f, 0.f, -Side);
		const float Flex = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(a, PalmL), a.Y)), -Rg.Ext, Rg.Flex);
		const float Dev = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(a.X, a.Y)), -Rg.Ulnar, Rg.Radial);
		const FVector a2 = (FVector(0, 1, 0) + FVector(1, 0, 0) * FMath::Tan(FMath::DegreesToRadians(Dev)) + PalmL * FMath::Tan(FMath::DegreesToRadians(Flex))).GetSafeNormal();
		const FQuat Sw = FQuat::FindBetweenNormals(FVector(0, 1, 0), a2);
		return (Sp.F0 * Tw * Sw * Sp.G.Inverse()).GetNormalized();
	}

	float Comfort(const FArmAngles& A, const FArmRanges& Rg)
	{
		auto N = [](float V, float Pos, float Neg) { const float x = V >= 0.f ? V / Pos : V / Neg; return x * x; };
		// a slightly pronated forearm and a straight wrist are the rest pose of a working hand
		return N(A.Pron - 20.f, Rg.Pron - 20.f, Rg.Sup + 20.f) + N(A.Flex, Rg.Flex, Rg.Ext) + N(A.Dev, Rg.Radial, Rg.Ulnar) + 0.25f * A.Over;
	}
}

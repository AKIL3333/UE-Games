#include "WNBodies.h"

namespace
{
	FVector IWorld(const FWNBody& Bd, const FVector& v) { return Bd.Q.RotateVector(Bd.InvI * Bd.Q.UnrotateVector(v)); }
	constexpr float Slop = 0.08f;
	bool Moves(const FWNBody& Bd) { return Bd.bDynamic && Bd.bAwake && !Bd.bKinematic; }
}

static void BoxPoints(TArray<FVector>& Pts, const FVector& H)
{
	// corners, points along every edge (at most 28 cm apart) and the face centres
	const int32 N[3] = { FMath::Max(1, FMath::RoundToInt(2 * H.X / 28.f)), FMath::Max(1, FMath::RoundToInt(2 * H.Y / 28.f)), FMath::Max(1, FMath::RoundToInt(2 * H.Z / 28.f)) };
	for (int32 ax = 0; ax < 3; ++ax)
	{
		const int32 b1 = (ax + 1) % 3, b2 = (ax + 2) % 3;
		for (int32 s1 = -1; s1 <= 1; s1 += 2)
			for (int32 s2 = -1; s2 <= 1; s2 += 2)
				for (int32 k = 0; k <= N[ax]; ++k)
				{
					if ((k == 0 || k == N[ax]) && ax != 0) continue;          // corners once (from the x edges)
					FVector p; p[ax] = -H[ax] + 2 * H[ax] * k / N[ax]; p[b1] = s1 * H[b1]; p[b2] = s2 * H[b2];
					Pts.Add(p);
				}
	}
	for (int32 ax = 0; ax < 3; ++ax) for (int32 s = -1; s <= 1; s += 2) { FVector p = FVector::ZeroVector; p[ax] = s * H[ax]; Pts.Add(p); }
}

int32 FWNBodies::AddBox(FName Name, const FVector& Size, float MassKg, const FVector& P, const FQuat& Q, bool bDynamic)
{
	FWNBody Bd; Bd.Name = Name; Bd.Shape = EWNShape::Box; Bd.Half = Size * 0.5f; Bd.Mass = MassKg;
	const FVector S2 = Size * Size;
	const FVector I(MassKg / 12.f * (S2.Y + S2.Z), MassKg / 12.f * (S2.X + S2.Z), MassKg / 12.f * (S2.X + S2.Y));
	Bd.InvMass = 1.f / MassKg; Bd.InvI = FVector(1.f / I.X, 1.f / I.Y, 1.f / I.Z);
	Bd.P = P; Bd.Q = Q; Bd.bDynamic = bDynamic;
	BoxPoints(Bd.Pts, Bd.Half);
	UpdateAABB(Bd);
	return B.Add(Bd);
}

int32 FWNBodies::AddCyl(FName Name, float Radius, float Length, float MassKg, const FVector& P, const FQuat& Q, bool bDynamic, int32 Rim)
{
	FWNBody Bd; Bd.Name = Name; Bd.Shape = EWNShape::Cyl; Bd.Half = FVector(Radius, Radius, Length * 0.5f); Bd.Mass = MassKg;
	const float Izz = 0.5f * MassKg * Radius * Radius, Ixx = MassKg * (3.f * Radius * Radius + Length * Length) / 12.f;
	Bd.InvMass = 1.f / MassKg; Bd.InvI = FVector(1.f / Ixx, 1.f / Ixx, 1.f / Izz);
	Bd.P = P; Bd.Q = Q; Bd.bDynamic = bDynamic;
	for (int32 r = -1; r <= 1; ++r)
		for (int32 k = 0; k < Rim; ++k)
		{
			const float a = 2.f * PI * (k + (r == 0 ? 0.5f : 0.f)) / Rim;
			Bd.Pts.Add(FVector(Radius * FMath::Cos(a), Radius * FMath::Sin(a), r * Length * 0.5f));
		}
	Bd.Pts.Add(FVector(0, 0, Length * 0.5f)); Bd.Pts.Add(FVector(0, 0, -Length * 0.5f));
	UpdateAABB(Bd);
	return B.Add(Bd);
}

void FWNBodies::AddStatic(const FVector& C, const FVector& H, float YawDeg) { S.Add(FWNStatic{ C, H, FQuat(FVector::UpVector, FMath::DegreesToRadians(YawDeg)) }); }

void FWNBodies::UpdateAABB(FWNBody& Bd)
{
	const FVector Ex = Bd.Shape == EWNShape::Box ? Bd.Half : FVector(Bd.Half.X, Bd.Half.X, Bd.Half.Z);
	FVector E = FVector::ZeroVector;
	const FVector Ax[3] = { Bd.Q.GetAxisX(), Bd.Q.GetAxisY(), Bd.Q.GetAxisZ() };
	for (int32 c = 0; c < 3; ++c) E[c] = FMath::Abs(Ax[0][c]) * Ex.X + FMath::Abs(Ax[1][c]) * Ex.Y + FMath::Abs(Ax[2][c]) * Ex.Z;
	Bd.AABBMin = Bd.P - E - FVector(2.f); Bd.AABBMax = Bd.P + E + FVector(2.f);
}

bool FWNBodies::InsideBox(const FVector& L, const FVector& Hh, FVector& Nl, float& Depth)
{
	const FVector D(Hh.X - FMath::Abs(L.X), Hh.Y - FMath::Abs(L.Y), Hh.Z - FMath::Abs(L.Z));
	if (D.X <= 0 || D.Y <= 0 || D.Z <= 0) return false;
	if (D.X <= D.Y && D.X <= D.Z) { Nl = FVector(FMath::Sign(L.X) == 0 ? 1.f : FMath::Sign(L.X), 0, 0); Depth = D.X; }
	else if (D.Y <= D.Z) { Nl = FVector(0, FMath::Sign(L.Y) == 0 ? 1.f : FMath::Sign(L.Y), 0); Depth = D.Y; }
	else { Nl = FVector(0, 0, FMath::Sign(L.Z) == 0 ? 1.f : FMath::Sign(L.Z)); Depth = D.Z; }
	return true;
}

bool FWNBodies::InsideCyl(const FVector& L, float R, float Hz, FVector& Nl, float& Depth)
{
	const float Rad = FVector2D(L.X, L.Y).Size(); const float Dr = R - Rad, Dz = Hz - FMath::Abs(L.Z);
	if (Dr <= 0 || Dz <= 0) return false;
	if (Dr < Dz && Rad > 1e-3f) { Nl = FVector(L.X / Rad, L.Y / Rad, 0); Depth = Dr; }
	else { Nl = FVector(0, 0, L.Z >= 0 ? 1.f : -1.f); Depth = Dz; }
	return true;
}

void FWNBodies::PointVsBody(int32 Ia, const FVector& Wp, int32 Ib, const FWNBody& Ob)
{
	if (Wp.X < Ob.AABBMin.X || Wp.Y < Ob.AABBMin.Y || Wp.Z < Ob.AABBMin.Z || Wp.X > Ob.AABBMax.X || Wp.Y > Ob.AABBMax.Y || Wp.Z > Ob.AABBMax.Z) return;
	const FVector L = Ob.ToLocal(Wp); FVector Nl; float D;
	const bool bIn = Ob.Shape == EWNShape::Box ? InsideBox(L, Ob.Half, Nl, D) : InsideCyl(L, Ob.Half.X, Ob.Half.Z, Nl, D);
	if (!bIn) return;
	Cs.Add(FContact{ Ia, Ib, Wp, Ob.Q.RotateVector(Nl), D, FVector::ZeroVector });
}

void FWNBodies::Collect()
{
	Cs.Reset();
	for (int32 i = 0; i < B.Num(); ++i)
	{
		FWNBody& A = B[i];
		if (!Moves(A)) continue;
		// the ground (z 0): exact for both shapes
		if (A.AABBMin.Z < 2.f)
		{
			if (A.Shape == EWNShape::Box)
			{
				for (const FVector& L : A.Pts) { const FVector Wp = A.ToWorld(L); if (Wp.Z < 0.f) Cs.Add(FContact{ i, -1, Wp, FVector::UpVector, -Wp.Z, FVector::ZeroVector }); }
			}
			else
			{
				const FVector Ax = A.Axis(); const FVector Dn(0, 0, -1); FVector D = Dn - Ax * FVector::DotProduct(Ax, Dn);
				for (int32 s = -1; s <= 1; s += 2)
				{
					const FVector C = A.P + Ax * (s * A.Half.Z);
					if (D.Size() > 1e-3f) { const FVector Lw = C + D.GetSafeNormal() * A.Half.X; if (Lw.Z < 0.f) Cs.Add(FContact{ i, -1, Lw, FVector::UpVector, -Lw.Z, FVector::ZeroVector }); }
					else
						for (int32 k = 0; k < 6; ++k)
						{
							const FVector O = (A.Q.GetAxisX() * FMath::Cos(k * PI / 3.f) + A.Q.GetAxisY() * FMath::Sin(k * PI / 3.f)) * A.Half.X * 0.95f;
							const FVector Wp = C + O; if (Wp.Z < 0.f) Cs.Add(FContact{ i, -1, Wp, FVector::UpVector, -Wp.Z, FVector::ZeroVector });
						}
				}
			}
		}
		// the static boxes
		for (const FWNStatic& St : S)
		{
			const FVector R(St.H.X + St.H.Y, St.H.X + St.H.Y, St.H.Z);
			if (A.AABBMax.X < St.C.X - R.X || A.AABBMin.X > St.C.X + R.X || A.AABBMax.Y < St.C.Y - R.Y || A.AABBMin.Y > St.C.Y + R.Y || A.AABBMax.Z < St.C.Z - R.Z || A.AABBMin.Z > St.C.Z + R.Z) continue;
			for (const FVector& L : A.Pts)
			{
				const FVector Wp = A.ToWorld(L); const FVector Ls = St.Q.UnrotateVector(Wp - St.C); FVector Nl; float D;
				if (InsideBox(Ls, St.H, Nl, D)) Cs.Add(FContact{ i, -1, Wp, St.Q.RotateVector(Nl), D, FVector::ZeroVector });
			}
		}
		// the capsules the game hands in (the hero's legs and body)
		for (const FWNCapsule& Cp : Caps)
		{
			if (!A.bShovable) continue;
			const FVector Mn = Cp.A.ComponentMin(Cp.B) - FVector(Cp.R), Mx = Cp.A.ComponentMax(Cp.B) + FVector(Cp.R);
			if (A.AABBMax.X < Mn.X || A.AABBMin.X > Mx.X || A.AABBMax.Y < Mn.Y || A.AABBMin.Y > Mx.Y || A.AABBMax.Z < Mn.Z || A.AABBMin.Z > Mx.Z) continue;
			for (const FVector& L : A.Pts)
			{
				const FVector Wp = A.ToWorld(L); const FVector Cl = FMath::ClosestPointOnSegment(Wp, Cp.A, Cp.B); const FVector D = Wp - Cl; const float Dd = D.Size();
				if (Dd < Cp.R && Dd > 1e-3f) Cs.Add(FContact{ i, -1, Wp, FVector(D.X, D.Y, FMath::Max(D.Z, 0.f)).GetSafeNormal(), Cp.R - Dd, Cp.V });
			}
		}
	}
	// body against body: each one's points inside the other's shape (pairs whose boxes overlap; one of them must move). A sleeper a moving
	// body reaches wakes first, so it takes its share of the blow in this very sub-step (asleep it would be an immovable wall)
	for (int32 i = 0; i < B.Num(); ++i)
		for (int32 j = i + 1; j < B.Num(); ++j)
		{
			FWNBody& A = B[i]; FWNBody& O = B[j];
			if (A.bCollideBodies && O.bCollideBodies && (Moves(A) || A.bKinematic) != (Moves(O) || O.bKinematic)
				&& !(A.AABBMax.X < O.AABBMin.X || A.AABBMin.X > O.AABBMax.X || A.AABBMax.Y < O.AABBMin.Y || A.AABBMin.Y > O.AABBMax.Y || A.AABBMax.Z < O.AABBMin.Z || A.AABBMin.Z > O.AABBMax.Z))
			{
				FWNBody& S2 = (Moves(A) || A.bKinematic) ? O : A; const FWNBody& M2 = (Moves(A) || A.bKinematic) ? A : O;
				if (S2.bDynamic && !S2.bKinematic && !S2.bAwake && M2.V.SizeSquared() > 100.f) { S2.bAwake = true; S2.SleepT = 0.f; }
			}
			if (!A.bCollideBodies || !O.bCollideBodies || (!Moves(A) && !Moves(O))) continue;
			if (!A.bDynamic && !A.bKinematic && !O.bDynamic && !O.bKinematic) continue;
			if (A.Group != 0 && A.Group == O.Group && (A.GroupT > 0.f || O.GroupT > 0.f)) continue;
			if (A.AABBMax.X < O.AABBMin.X || A.AABBMin.X > O.AABBMax.X || A.AABBMax.Y < O.AABBMin.Y || A.AABBMin.Y > O.AABBMax.Y || A.AABBMax.Z < O.AABBMin.Z || A.AABBMin.Z > O.AABBMax.Z) continue;
			if (Moves(A)) for (const FVector& L : A.Pts) PointVsBody(i, A.ToWorld(L), j, O);
			if (Moves(O)) for (const FVector& L : O.Pts) PointVsBody(j, O.ToWorld(L), i, A);
		}
	Contacts = Cs.Num(); MaxContacts = FMath::Max(MaxContacts, Contacts);
}

void FWNBodies::Solve(float H)
{
	for (int32 it = 0; it < 10; ++it)
		for (const FContact& C : Cs)
		{
			FWNBody& A = B[C.A]; FWNBody* O = C.Bi >= 0 ? &B[C.Bi] : nullptr;
			const bool bAm = Moves(A), bOm = O && Moves(*O);
			const FVector Ra = C.P - A.P, Rb = O ? C.P - O->P : FVector::ZeroVector;
			const FVector Vb = O ? O->VelAt(C.P) : C.Kv;
			const FVector Vr = A.VelAt(C.P) - Vb; const float Vn = FVector::DotProduct(Vr, C.N);
			if (Vn >= 0.f) continue;
			auto K = [&](const FVector& Dir)
			{
				float k = bAm ? A.InvMass + FVector::DotProduct(Dir, FVector::CrossProduct(IWorld(A, FVector::CrossProduct(Ra, Dir)), Ra)) : 0.f;
				if (bOm) k += O->InvMass + FVector::DotProduct(Dir, FVector::CrossProduct(IWorld(*O, FVector::CrossProduct(Rb, Dir)), Rb));
				return FMath::Max(k, 1e-6f);
			};
			const float E = (-Vn > 80.f && it == 0) ? FMath::Min(A.Restitution, O ? O->Restitution : 0.3f) : 0.f;
			const float J = -(1.f + E) * Vn / K(C.N);
			auto Apply = [&](const FVector& Imp)
			{
				if (bAm) { A.V += Imp * A.InvMass; A.W += IWorld(A, FVector::CrossProduct(Ra, Imp)); }
				if (bOm) { O->V -= Imp * O->InvMass; O->W -= IWorld(*O, FVector::CrossProduct(Rb, Imp)); }
			};
			Apply(C.N * J);
			if (DebugA >= 0 && (C.A == DebugA || C.Bi == DebugA) && C.Bi >= 0 && DebugLogs < 40 && it == 0)
			{
				++DebugLogs;
				UE_LOG(LogTemp, Display, TEXT("WN_CONTACT a=%s b=%s n=(%.2f %.2f %.2f) vn=%.1f j=%.2f k=%.4f am=%d bm=%d depth=%.2f va=(%.0f %.0f %.0f) vb=(%.0f %.0f %.0f)"),
					*A.Name.ToString(), *O->Name.ToString(), C.N.X, C.N.Y, C.N.Z, Vn, J, K(C.N), bAm ? 1 : 0, bOm ? 1 : 0, C.Depth, A.V.X, A.V.Y, A.V.Z, O->V.X, O->V.Y, O->V.Z);
			}
			A.ImpactSpeed = FMath::Max(A.ImpactSpeed, -Vn); if (O) O->ImpactSpeed = FMath::Max(O->ImpactSpeed, -Vn);
			// friction (Coulomb, against the new relative velocity)
			const FVector Vr2 = A.VelAt(C.P) - (O ? O->VelAt(C.P) : C.Kv); FVector Vt = Vr2 - C.N * FVector::DotProduct(Vr2, C.N);
			const float Vts = Vt.Size();
			if (Vts > 1e-3f)
			{
				const FVector T = Vt / Vts; const float Mu = FMath::Sqrt(A.Friction * (O ? O->Friction : 0.7f));
				const float Jt = FMath::Min(Vts / K(T), Mu * J);
				Apply(-T * Jt);
			}
			// a sleeper struck by something moving wakes
			if (O && !O->bAwake && O->bDynamic && -Vn > 5.f) { O->bAwake = true; O->SleepT = 0.f; }
		}
	// the push-out: each moving body by the deepest contact's share along its normal (summed per body, averaged)
	TArray<FVector> Push; Push.Init(FVector::ZeroVector, B.Num()); TArray<int32> Np; Np.Init(0, B.Num());
	for (const FContact& C : Cs)
	{
		if (C.Depth <= Slop) continue;
		FWNBody& A = B[C.A]; FWNBody* O = C.Bi >= 0 ? &B[C.Bi] : nullptr;
		const bool bAm = Moves(A), bOm = O && Moves(*O);
		const float Wa = bAm ? A.InvMass : 0.f, Wb = bOm ? O->InvMass : 0.f, Ws = FMath::Max(Wa + Wb, 1e-6f);
		const FVector D = C.N * (C.Depth - Slop) * 0.45f;
		if (bAm) { Push[C.A] += D * (Wa / Ws); ++Np[C.A]; }
		if (bOm) { Push[C.Bi] -= D * (Wb / Ws); ++Np[C.Bi]; }
	}
	for (int32 i = 0; i < B.Num(); ++i) if (Np[i] > 0) B[i].P += Push[i] / FMath::Max(1.f, Np[i] * 0.5f);
}

void FWNBodies::SubStep(float H)
{
	for (FWNBody& A : B)
	{
		if (!Moves(A)) continue;
		A.V.Z += Gravity * H;
		A.V *= FMath::Max(0.f, 1.f - A.LinDamp * H); A.W *= FMath::Max(0.f, 1.f - A.AngDamp * H);
		if (A.Shape == EWNShape::Cyl && A.AABBMin.Z < 1.5f) A.W *= FMath::Max(0.f, 1.f - A.RollDamp * H);   // rolling resistance on the ground
	}
	Collect();
	Solve(H);
	for (FWNBody& A : B)
	{
		A.GroupT = FMath::Max(0.f, A.GroupT - H);
		if (!Moves(A)) { UpdateAABB(A); continue; }
		A.P += A.V * H;
		const FQuat Wq(A.W.X, A.W.Y, A.W.Z, 0.f); FQuat Dq = Wq * A.Q; Dq *= 0.5f * H;
		A.Q = FQuat(A.Q.X + Dq.X, A.Q.Y + Dq.Y, A.Q.Z + Dq.Z, A.Q.W + Dq.W); A.Q.Normalize();
		UpdateAABB(A);
		// sleep when still
		if (A.V.SizeSquared() < 9.f && A.W.SizeSquared() < 0.004f) { A.SleepT += H; if (A.SleepT > 0.6f) { A.bAwake = false; A.V = A.W = FVector::ZeroVector; } }
		else A.SleepT = 0.f;
	}
}

void FWNBodies::Step(float Dt)
{
	for (FWNBody& A : B) { A.ImpactSpeed = 0.f; UpdateAABB(A); }
	const int32 N = FMath::Max(1, FMath::RoundToInt(Dt * 240.f)); const float H = Dt / N;
	for (int32 k = 0; k < N; ++k) SubStep(H);
}

bool FWNBodies::TopAt(int32 I, const FVector2D& Xy, float& OutZ) const
{
	if (!B.IsValidIndex(I)) return false;
	const FWNBody& Bd = B[I]; const FVector Up = Bd.Q.GetAxisZ();
	if (FMath::Abs(Up.Z) < 0.94f) return false;                        // only an upright crate or drum is walkable
	const FVector L = Bd.Q.UnrotateVector(FVector(Xy.X, Xy.Y, Bd.P.Z) - Bd.P);
	const bool bIn = Bd.Shape == EWNShape::Box ? (FMath::Abs(L.X) < Bd.Half.X && FMath::Abs(L.Y) < Bd.Half.Y) : FVector2D(L.X, L.Y).Size() < Bd.Half.X;
	if (!bIn) return false;
	OutZ = Bd.P.Z + FMath::Abs(Up.Z) * Bd.Half.Z; return true;
}

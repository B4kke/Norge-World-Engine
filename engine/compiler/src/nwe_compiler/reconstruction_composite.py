"""Experimental continuous multi-plane roofs from deterministic consensus fits.

Search max(min(A,B),min(C,D)) and min(max(A,B),max(C,D)) envelopes.
The former represents intersecting gables, the latter intersecting valleys.
No inferred roof is admitted as surveyed geometry.
"""
from __future__ import annotations
from itertools import combinations
import numpy as np

def discover_planes(xy,z,train,*,threshold=.16,limit=8,seed=2026):
    # Fit only training observations. Deterministic seeded consensus,
    # followed by robust refitting and removal of supported observations.
    from .reconstruction_roof import robust_fit
    a=np.column_stack((np.ones(len(xy)),xy))
    remaining=np.flatnonzero(train)
    rng=np.random.default_rng(seed)
    planes=[]
    min_support=max(10,int(train.sum()*.055))
    for _ in range(limit):
        if len(remaining)<min_support: break
        # Score a bounded, representative subset before refitting on all.
        pool=remaining if len(remaining)<=2500 else np.sort(rng.choice(remaining,2500,replace=False))
        best=None
        for ids in (rng.choice(pool,3,replace=False) for _ in range(240)):
            if abs(np.linalg.det(a[ids]))<.15: continue
            c=np.linalg.solve(a[ids],z[ids])
            if np.hypot(*c[1:])>2: continue
            error=np.abs(z[pool]-a[pool]@c)
            mask=error<=threshold
            n=int(mask.sum())
            score=(n,-float(error[mask].sum()))
            if best is None or score>best[0]: best=(score,c)
        if best is None: break
        mask=np.abs(z[remaining]-a[remaining]@best[1])<=threshold
        if mask.sum()<min_support: break
        support=remaining[mask]
        coef=robust_fit(a[support],z[support])
        if coef is None: break
        if np.linalg.matrix_rank(a[support])<3 or np.ptp(xy[support,0])<.5 or np.ptp(xy[support,1])<.5: break
        # Disallow nearly identical planes over the complete training extent.
        if not any(np.sqrt(np.mean((a[train]@(coef-p))**2))<.12 for p in planes):
            planes.append(coef)
        remaining=remaining[~mask]
    return np.asarray(planes)

def envelope_values(design,planes,kind):
    v=design@np.asarray(planes).T
    if kind=="cross-gable":
        return np.maximum(np.minimum(v[:,0],v[:,1]),np.minimum(v[:,2],v[:,3]))
    if kind=="cross-valley":
        return np.minimum(np.maximum(v[:,0],v[:,1]),np.maximum(v[:,2],v[:,3]))
    raise ValueError("unknown envelope")

def fit_composite(xy,z,train,validation,test,*,max_rmse=.35):
    planes=discover_planes(xy,z,train)
    if len(planes)<4: return None
    a=np.column_stack((np.ones(len(xy)),xy))
    best=None
    # Four distinct planes, all three pairings, two continuous envelopes.
    for ids in combinations(range(len(planes)),4):
        for order in [(0,1,2,3),(0,2,1,3),(0,3,1,2)]:
            p=planes[[ids[i] for i in order]]
            for kind in ("cross-gable","cross-valley"):
                # Each contributing plane must cover a meaningful portion.
                pred=envelope_values(a[train],p,kind)
                active=np.argmin(np.abs(a[train]@p.T-pred[:,None]),axis=1)
                if np.min(np.bincount(active,minlength=4))<max(7,int(train.sum()*.035)): continue
                err=z[validation]-envelope_values(a[validation],p,kind)
                rmse=float(np.sqrt(np.mean(err**2)))
                if best is None or rmse<best[0]: best=(rmse,kind,p)
    if best is None: return None
    rmse,kind,p=best
    # Neither plane discovery nor choice uses the final holdout.
    err=z[test]-envelope_values(a[test],p,kind)
    test_rmse=float(np.sqrt(np.mean(err**2)))
    inlier=float(np.mean(np.abs(z-envelope_values(a,p,kind))<=max(.2,max_rmse*1.5)))
    return {"kind":kind,"planes":p.tolist(),"coefficients":[],"selection_rmse_m":rmse,
            "holdout_rmse_m":test_rmse,"inlier_fraction":inlier,
            "consensus_planes":len(planes),"holdout_accepted":bool(test_rmse<=max_rmse and inlier>=.8)}

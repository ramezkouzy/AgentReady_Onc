"""Independent matrix checks of scoring, regression, provenance and score bounds."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
import patsy
from scipy.special import expit
from scipy import stats
from composite_measures import WEIGHTS,DOMAINS

ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ.get('ARO_ANALYSIS_OUT',ROOT/'outputs/analysis_2026_11_28')).resolve()
d=pd.read_csv(OUT/'composite_url_scores.csv');program=pd.read_csv(OUT/'composite_program_scores.csv')
weights=np.array([w for _,w in WEIGHTS.values()],float)
values=d[list(WEIGHTS)].to_numpy(float);known=np.isfinite(values)
assert len(d)==1204 and len(program)==1374 and d.page_id.is_unique and program.hospital_id.is_unique
assert np.nanmin(values)>=0 and np.nanmax(values)<=1
available=known@weights;earned=np.nan_to_num(values,nan=0)@weights
assert np.allclose(available,d.observed_points) and np.allclose(earned,d.earned_points)
assert np.allclose(d.lower_bound,earned) and np.allclose(d.upper_bound,earned+100-available)
assert d.strict_composite.notna().eq(available==100).all()
assert np.allclose(d.loc[available==100,'strict_composite'],earned[available==100])
domain_available=[];domain_normalized=[]
for domain in DOMAINS:
    mask=np.array([name==domain for name,w in WEIGHTS.values()])
    den=known[:,mask]@weights[mask];numer=np.nan_to_num(values[:,mask],nan=0)@weights[mask]
    domain_available.append(den);domain_normalized.append(np.divide(25*numer,den,out=np.full(len(den),np.nan),where=den>0))
qualified=np.all(np.column_stack(domain_available)>=20,axis=1)
assert d.coverage_qualified_composite.notna().eq(qualified).all()
assert np.allclose(d.loc[qualified,'coverage_qualified_composite'],np.column_stack(domain_normalized).sum(axis=1)[qualified])
assert (d.lower_bound<=d.upper_bound+1e-10).all()
assert d.lower_bound.ge(-1e-10).all() and d.upper_bound.le(100+1e-10).all()

# Recompute all four added models with linear algebra, not a second statistical fit.
inventory=json.loads((OUT/'composite_model_inventory.json').read_text());models=pd.read_csv(OUT/'composite_models.csv')
TIERS=['nci','academic','large_community','small_community'];program['tier_group']=pd.Categorical(program.tier,categories=TIERS)
checks=[]
for m in inventory:
    assert m['status']=='estimated',m
    frame=program[program.tier.isin(TIERS)].copy()
    frame['edge_group']=frame.edge_signal.map(lambda x:'cloudflare' if x=='cloudflare' else 'other_or_not_detected' if isinstance(x,str) else np.nan)
    frame=frame.dropna(subset=[m['outcome'],'rural_indicator','safety_net_indicator','path_or_query','institutional_subdomain','edge_group'])
    if m['model']=='MixedLM':
        frame=frame[frame.apply(lambda x:isinstance(x.mapped_domain,str) and isinstance(x.effective_origin,str) and
                               (x.effective_origin.split('://',1)[1].split(':',1)[0]==x.mapped_domain or x.effective_origin.split('://',1)[1].split(':',1)[0].endswith('.'+x.mapped_domain)),axis=1)]
    yf,xf=patsy.dmatrices(m['formula'],frame,return_type='dataframe');y=yf.to_numpy().ravel();X=xf.to_numpy();frame=frame.loc[xf.index]
    rows=models[models.outcome.eq(m['outcome'])&models.model.eq(m['model'])].set_index('term').loc[xf.columns]
    n,k=X.shape;assert n==m['program_n']
    if m['model']=='MixedLM':
        residual=m['residual_variance'];random=m['random_intercept_variance']
        groups=frame.mapped_domain.to_numpy();VinvX=np.empty_like(X);Vinvy=np.empty_like(y)
        for group in np.unique(groups):
            mask=groups==group;ng=int(mask.sum());
            VinvX[mask]=(X[mask]-random/(residual+ng*random)*X[mask].sum(axis=0))/residual
            Vinvy[mask]=(y[mask]-random/(residual+ng*random)*y[mask].sum())/residual
        beta=np.linalg.solve(X.T@VinvX,X.T@Vinvy)
        assert np.allclose(beta,rows.estimate,atol=1e-7)
        assert np.unique(groups).size==m['clusters'] and random>=0 and residual>0 and m['converged']
        checks.append(dict(model=m['model'],n=n,conditional_GLS_coefficients_verified=True));continue
    groups=frame.cluster_id.to_numpy();G=np.unique(groups).size;assert G==m['clusters']
    if m['model']=='Clustered OLS':
        beta=np.linalg.lstsq(X,y,rcond=None)[0];errors=y-X@beta;bread=np.linalg.inv(X.T@X)
        se_export=(rows.ci_high.to_numpy()-rows.ci_low.to_numpy())/(2*stats.t.ppf(.975,G-1))
        assert np.allclose(beta,rows.estimate,atol=1e-8)
    else:
        beta=np.log(rows.estimate.to_numpy());prob=expit(X@beta);errors=y-prob
        assert np.max(abs(X.T@errors))<1e-6
        bread=np.linalg.inv(X.T@(X*(prob*(1-prob))[:,None]))
        se_export=(np.log(rows.ci_high.to_numpy())-np.log(rows.ci_low.to_numpy()))/(2*stats.norm.ppf(.975))
    group_scores=np.stack([(X[groups==g]*errors[groups==g,None]).sum(axis=0) for g in np.unique(groups)])
    cov=bread@group_scores.T@group_scores@bread*G/(G-1)*(n-1)/(n-k)
    assert np.allclose(np.sqrt(np.diag(cov)),se_export,atol=1e-8,rtol=1e-7)
    checks.append(dict(model=m['model'],outcome=m['outcome'],n=n,cluster_sandwich_verified=True))

evidence=json.loads((OUT/'composite_evidence_manifest.json').read_text())
if os.environ.get('ARO_VERIFY_ARCHIVES','1')=='1':
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in evidence['files'].items())
    archive_check='all '+str(len(evidence['files']))+' archived input hashes verified'
else:archive_check='portable rerun uses exported measured features; raw archives remain in original workspace'
summary=dict(listed_url_scores_checked=len(d),program_links_checked=len(program),strict_scores=int(d.strict_composite.notna().sum()),
             coverage_qualified_scores=int(qualified.sum()),unknowns_not_imputed_as_zero=True,all_score_bounds_verified=True,
             models_independently_verified=checks,archived_evidence=archive_check,website_scans_repeated=0)
(OUT/'composite_verification.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))

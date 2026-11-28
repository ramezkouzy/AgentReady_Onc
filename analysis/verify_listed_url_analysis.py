"""Independent numerical checks of exported reanalysis results, without statsmodels fitting."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import patsy
from scipy import stats
from scipy.special import expit

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('ARO_ANALYSIS_OUT', ROOT/'outputs/analysis_2026_11_28')).resolve()
data=pd.read_csv(OUT/'program_analysis_data.csv')
TIERS=['nci','academic','large_community','small_community']
data['tier_group']=pd.Categorical(data.tier,categories=TIERS)
inventory=json.loads((OUT/'model_inventory.json').read_text())
export=pd.read_csv(OUT/'clustered_models.csv')
checks=[]
for spec in inventory:
    assert spec['status']=='estimated',spec
    df=data[data.tier.isin(TIERS)].copy()
    outcome,analysis=spec['outcome'],spec['analysis']
    if analysis=='Current wave only':
        df=df[df['lh_wave' if outcome=='lh_agentic' else 'cf_wave'].eq('current')]
    if analysis=='Exclude identity review flags':
        df=df[df.identity_review_flag.fillna(True).eq(False)]
    yf,xf=patsy.dmatrices(spec['formula'],df,return_type='dataframe')
    y,X=yf.to_numpy().ravel(),xf.to_numpy()
    used=df.loc[xf.index]
    n,k=X.shape;groups=used.cluster_id.to_numpy();unique=np.unique(groups);G=len(unique)
    assert n==spec['complete_case_n'] and G==spec['clusters']
    rows=export[export.outcome.eq(outcome)&export.analysis.eq(analysis)].set_index('term').loc[xf.columns]
    correction=G/(G-1)*(n-1)/(n-k)
    if spec['model']=='OLS':
        beta=np.linalg.lstsq(X,y,rcond=None)[0]
        residual=y-X@beta
        bread=np.linalg.inv(X.T@X)
        critical=stats.t.ppf(.975,G-1)
        exported_beta=rows.estimate.to_numpy()
        exported_se=(rows.ci_high.to_numpy()-rows.ci_low.to_numpy())/(2*critical)
        tier_idx=[i for i,c in enumerate(xf.columns) if c.startswith('C(tier_group')]
    else:
        beta=np.log(rows.estimate.to_numpy())
        prob=expit(X@beta)
        residual=y-prob
        assert np.max(np.abs(X.T@residual))<1e-6
        bread=np.linalg.inv(X.T@(X*(prob*(1-prob))[:,None]))
        critical=stats.norm.ppf(.975)
        exported_beta=beta
        exported_se=(np.log(rows.ci_high.to_numpy())-np.log(rows.ci_low.to_numpy()))/(2*critical)
    # Sandwich covariance independently assembled from cluster residual-score sums.
    cluster_scores=np.stack([np.sum(X[groups==g]*residual[groups==g,None],axis=0) for g in unique])
    covariance=bread@cluster_scores.T@cluster_scores@bread*correction
    se=np.sqrt(np.diag(covariance))
    assert np.allclose(beta,exported_beta,atol=1e-8)
    assert np.allclose(se,exported_se,rtol=1e-7,atol=1e-8)
    if spec['model']=='OLS':
        b=beta[tier_idx];tier_covariance=covariance[np.ix_(tier_idx,tier_idx)]
        F=(b@np.linalg.solve(tier_covariance,b))/len(b)
        p=stats.f.sf(F,len(b),G-1)
        assert abs(p-spec['joint_tier_p'])<1e-8
    checks.append(dict(outcome=outcome,analysis=analysis,n=n,clusters=G,
                       coefficient_and_cluster_se_check=True))

u=pd.read_csv(OUT/'url_analysis_data.csv').dropna(subset=['normalized_request_url']).sort_values('page_id').drop_duplicates('normalized_request_url')
corr=pd.read_csv(OUT/'correlations.csv')
metrics={'Lighthouse agentic category (0–100)':'lh_agentic','Lighthouse accessibility (0–100)':'lh_accessibility',
         'Cloudflare seven-check Content Site profile (0–100)':'cf_content',
         'Same-navigation initial HTML token coverage (%)':'initial_coverage'}
for _,row in corr[corr.analysis.eq('All waves')].iterrows():
    pairs=u[[metrics[row.x],metrics[row.y]]].dropna()
    rho=np.corrcoef(stats.rankdata(pairs.iloc[:,0]),stats.rankdata(pairs.iloc[:,1]))[0,1]
    assert len(pairs)==row.n and abs(rho-row.rho)<1e-12

input_hashes=json.loads((OUT/'input_manifest.json').read_text())
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in input_hashes.items())
bundle=Path(os.environ['ARO_INPUT_BUNDLE']).resolve() if os.environ.get('ARO_INPUT_BUNDLE') else None
source=json.loads(((bundle/'pages') if bundle else ROOT/'expanded_audit/runs/pages_full_v2').joinpath('source_manifest.json').read_text())
for name,expected in source['source_sha256'].items():
    assert hashlib.sha256(((bundle/'cohort') if bundle else Path(source['source_directory'])).joinpath(name).read_bytes()).hexdigest()==expected
result=dict(models_independently_checked=len(checks),checks=checks,
            main_correlations_rank_pearson_verified=4,original_collection_source_hashes_match=True,
            all_analysis_input_hashes_unchanged=True,
            method='NumPy least squares and independently assembled finite-sample cluster sandwich; GLM score equations and Hessian sandwich; Pearson of ranks')
(OUT/'independent_verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='checks'},indent=2))

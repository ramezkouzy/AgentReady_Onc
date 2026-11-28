"""Source-aware coverage, conservative sensitivity and independent OLS checks."""
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from composite_measures import WEIGHTS, score

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('ARO_ANALYSIS_OUT',ROOT/'outputs/analysis_2026_11_28_recovered')).resolve()
REC=Path(os.environ.get('ARO_RECOVERY_BUNDLE',ROOT/'outputs/composite_recovery_2026_11_28')).resolve()
BASE=Path(os.environ.get('ARO_BASELINE_RESULTS',ROOT/'outputs/analysis_2026_11_28')).resolve()
d=pd.read_csv(OUT/'composite_url_scores.csv');program=pd.read_csv(OUT/'composite_program_scores.csv')
status=pd.read_csv(REC/'url_recovery_status.csv');d=d.merge(status[['page_id','direct_component_count','source_scope_consistent','scope_qualified_strict_composite']],on='page_id',validate='one_to_one')
original=pd.read_csv(BASE/'composite_url_scores.csv');archive=pd.read_csv(REC/'archive_measurements.csv')
archive['strict_composite']=[score({k:None if pd.isna(r[k]) else float(r[k]) for k in WEIGHTS})['strict_composite'] for _,r in archive.iterrows()]
archive=archive.merge(original[['page_id','cluster_id']],on='page_id',validate='one_to_one')
corrected=original.copy();corrections=pd.read_csv(REC/'baseline_corrections.csv')
for _,r in corrections.iterrows():corrected.loc[corrected.page_id.eq(r.page_id),r.component]=r.corrected_value
corrected['strict_composite']=[score({k:None if pd.isna(r[k]) else float(r[k]) for k in WEIGHTS})['strict_composite'] for _,r in corrected.iterrows()]

def summary(frame,label,field='strict_composite'):
    observed=frame.dropna(subset=[field]);values=observed[field]
    groups=[g[field].to_numpy(float) for _,g in observed.dropna(subset=['cluster_id']).groupby('cluster_id',sort=True)]
    ci=[np.nan,np.nan]
    if len(groups)>=3:
        rng=np.random.default_rng(20261128);medians=[]
        for _ in range(2000):medians.append(np.median(np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))])))
        ci=np.quantile(medians,[.025,.975])
    return dict(analysis=label,observed_urls=len(observed),missing_urls=1204-len(observed),median=values.median(),q1=values.quantile(.25),q3=values.quantile(.75),median_ci_low=ci[0],median_ci_high=ci[1])

stages=[summary(original,'Original delivered baseline'),summary(corrected,'Baseline after documented coding corrections'),
        summary(archive,'Archive-only supplement'),summary(d,'Completed best-available evidence supplement'),
        summary(d[d.source_scope_consistent],'Exclude source-scope/status conflicts'),
        summary(d[d.direct_component_count.eq(0)],'No direct-client component evidence'),
        summary(d,'Coverage-qualified sensitivity',field='coverage_qualified_composite')]
pd.DataFrame(stages).to_csv(OUT/'recovery_score_sensitivities.csv',index=False)
paired=original[['page_id','strict_composite']].merge(d[['page_id','strict_composite']],on='page_id',suffixes=('_baseline','_recovered')).dropna()
paired['change']=paired.strict_composite_recovered-paired.strict_composite_baseline
paired.to_csv(OUT/'recovery_paired_complete_scores.csv',index=False)
program=program.merge(status[['page_id','source_scope_consistent','direct_component_count','missing_component_count']],on='page_id',how='left',validate='many_to_one')
strata=[]
for tier,g in program.groupby('tier',dropna=False):
    strata.append(dict(tier=tier,program_records=len(g),complete_composite_programs=int(g.strict_composite.notna().sum()),
        scope_qualified_complete=int((g.strict_composite.notna()&g.source_scope_consistent.eq(True)).sum()),
        any_direct_component=int(g.direct_component_count.gt(0).sum()),median_missing_components=g.missing_component_count.median()))
pd.DataFrame(strata).to_csv(OUT/'recovery_completeness_by_tier.csv',index=False)

# Two predeclared source-quality sensitivity fits use exactly the same complete-
# case OLS formula and cluster units as the main composite OLS. Coefficients and
# covariance are independently reconstructed below from NumPy matrix operations.
formula='strict_composite ~ C(tier_group, Treatment(reference="nci")) + rural_indicator + safety_net_indicator + path_or_query + institutional_subdomain + C(edge_group)'
program['tier_group']=pd.Categorical(program.tier,categories=['nci','academic','large_community','small_community'])
program['edge_group']=program.edge_signal.map(lambda x:'cloudflare' if x=='cloudflare' else 'other_or_not_detected' if isinstance(x,str) else np.nan)
models=[];inventory=[]
for label,frame in [('Exclude source-scope/status conflicts',program[program.source_scope_consistent.eq(True)]),
                    ('No direct-client component evidence',program[program.direct_component_count.eq(0)])]:
    frame=frame.dropna(subset=['strict_composite','tier_group','rural_indicator','safety_net_indicator','path_or_query','institutional_subdomain','edge_group','cluster_id'])
    fit=smf.ols(formula,frame);n,k=fit.exog.shape;groups=frame.cluster_id.to_numpy();G=len(np.unique(groups))
    if G<3 or n<=k or np.linalg.matrix_rank(fit.exog)<k:
        inventory.append(dict(analysis=label,status='not_estimable',program_n=n,clusters=G,formula=formula));continue
    result=fit.fit(cov_type='cluster',cov_kwds={'groups':groups,'use_correction':True},use_t=True)
    X=fit.exog;y=fit.endog;beta=np.linalg.lstsq(X,y,rcond=None)[0];residual=y-X@beta;bread=np.linalg.inv(X.T@X)
    scores=np.stack([(X[groups==g]*residual[groups==g,None]).sum(axis=0) for g in np.unique(groups)])
    cov=bread@scores.T@scores@bread*G/(G-1)*(n-1)/(n-k)
    se=np.sqrt(np.diag(cov));assert np.allclose(beta,result.params,atol=1e-9) and np.allclose(se,result.bse,atol=1e-8)
    critical=stats.t.ppf(.975,G-1);p=2*stats.t.sf(abs(beta/se),G-1);q=np.full(k,np.nan);q[1:]=multipletests(p[1:],method='fdr_bh')[1]
    for i,term in enumerate(fit.exog_names):models.append(dict(analysis=label,term=term,estimate=beta[i],ci_low=beta[i]-critical*se[i],ci_high=beta[i]+critical*se[i],p_value=p[i],q_value=q[i],program_n=n,clusters=G))
    inventory.append(dict(analysis=label,status='estimated',program_n=n,clusters=G,formula=formula,coefficient_and_cluster_covariance_independently_verified=True))
pd.DataFrame(models).to_csv(OUT/'recovery_sensitivity_models.csv',index=False)
(OUT/'recovery_sensitivity_model_inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')
(OUT/'recovery_analysis_summary.json').write_text(json.dumps({'stage_summaries':stages,'paired_complete_urls':len(paired),
    'paired_changed_scores':int(paired.change.abs().gt(1e-10).sum()),'paired_max_absolute_change':float(paired.change.abs().max()) if len(paired) else None,
    'interpretation':'Each stage has a selected complete-case sample; changing stage medians does not measure longitudinal improvement. Source-quality sensitivities do not correct all measurement heterogeneity or missing-not-at-random selection.',
    'source_quality_models':inventory},indent=2)+'\n')
print(json.dumps({'coverage_stages':[(x['analysis'],x['observed_urls']) for x in stages],'source_quality_models':inventory},indent=2))

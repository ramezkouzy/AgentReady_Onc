"""Add the plan's four-domain composite and related analyses to the saved rerun."""
import hashlib
import json
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
from composite_measures import WEIGHTS,DOMAINS,score,tri_and,tri_or

ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ.get('ARO_ANALYSIS_OUT',ROOT/'outputs/analysis_2026_11_28')).resolve()
SEED=20261128;B=2000;TIERS=['nci','academic','large_community','small_community']
def read(name):return pd.read_csv(OUT/name)
def clean(x):
    if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple,np.ndarray)):return [clean(v) for v in x]
    if isinstance(x,(np.integer,)):return int(x)
    if isinstance(x,(np.bool_,)):return bool(x)
    if isinstance(x,(float,np.floating)):return float(x) if np.isfinite(x) else None
    return x
def dump(n,x):(OUT/n).write_text(json.dumps(clean(x),indent=2,allow_nan=False))
def describe(x):
    x=pd.Series(x).dropna()
    return dict(n=len(x),median=x.median() if len(x) else None,q1=x.quantile(.25) if len(x) else None,
                q3=x.quantile(.75) if len(x) else None,mean=x.mean() if len(x) else None)
def bootstrap(d,cols,func):
    d=d.dropna(subset=cols+['cluster_id']);groups=[g[cols].to_numpy(float) for _,g in d.groupby('cluster_id',sort=True)]
    if len(groups)<3:return None,None
    rng=np.random.default_rng(SEED);values=[]
    for _ in range(B):
        a=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))])
        if len(cols)==1 or all(np.ptp(a[:,i])>0 for i in range(len(cols))):values.append(func(a))
    return np.quantile(values,[.025,.975]) if values else (None,None)

features=read('composite_measurements.csv');base=read('url_analysis_data.csv')
assert len(features)==1204 and features.page_id.is_unique
features=features.merge(base[['page_id','cluster_id','normalized_request_url','identity_review_flag',
                              'lh_agentic','lh_accessibility','cf_content','lh_wave','cf_wave']],on='page_id',validate='one_to_one')
domain_keys=['access_governance','machine_delivery','semantic_js','protocols_trust']
scored=[]
for _,row in features.iterrows():
    values={k:None if pd.isna(row[k]) else float(row[k]) for k in WEIGHTS}
    result=score(values);result.pop('domains')
    domains=score(values)['domains']
    for key,name in zip(domain_keys,DOMAINS):
        result[key+'_score']=domains[name]['complete_score'];result[key+'_observed_points']=domains[name]['observed_points']
        result[key+'_prorated_score']=domains[name]['observed_normalized_score']
    # Sensitivities use the same complete-component subset for comparable rankings.
    result['no_protocol_manifest_composite']=None
    result['all_semantics_required_composite']=None
    result['same_navigation_composite']=None
    if result['strict_composite'] is not None:
        result['no_protocol_manifest_composite']=result['strict_composite']-domains[DOMAINS[3]]['earned_points']+25*(domains[DOMAINS[3]]['earned_points']-values['protocol']*10)/15
        sem_all=float(values['semantic_controls']==1)
        result['all_semantics_required_composite']=result['strict_composite']-7*values['semantic_controls']+7*sem_all
        if pd.notna(row.get('same_navigation_ssr_ratio')):
            result['same_navigation_composite']=result['strict_composite']-10*values['ssr_ratio']+10*row.same_navigation_ssr_ratio
    scored.append(result)
data=pd.concat([features.reset_index(drop=True),pd.DataFrame(scored)],axis=1)
assert data.strict_composite.between(0,100).all() or data.strict_composite.dropna().between(0,100).all()

def archetype(row):
    def val(k):return None if pd.isna(row[k]) else float(row[k])
    # Precedence is an explicit addition; the four source definitions overlap and leave gaps.
    blocked=None if pd.isna(row.access_http) else 0.
    if row.access_http==0:
        # HTTP 404/500 is not inferred to be a WAF; inspect the saved technical state below.
        blocked=float(row.http_status in [403,429] or row.http_state=='challenge_signature') if pd.notna(row.http_status) else None
    blocked=tri_or([blocked,None if pd.isna(row.all_retrieval_blocked) else row.all_retrieval_blocked])
    landmarks=None if pd.isna(row.main_landmarks) else float(row.main_landmarks>0 or row.nav_landmarks>0)
    any_schema=val('any_schema_markup')
    opaque=tri_and([val('access_http'),tri_or([None if pd.isna(row.ssr_ratio) else float(row.ssr_ratio<.5),
                         tri_and([None if landmarks is None else float(not landmarks),None if any_schema is None else float(not any_schema)])])])
    native=tri_or([val('markdown'),val('llms_within_ceiling'),val('content_signal'),val('protocol')])
    ready=tri_and([val('functional_accessibility'),native])
    seo=tri_and([val('access_http'),None if pd.isna(row.ssr_ratio) else float(row.ssr_ratio>=.5),
                 val('sitemap'),any_schema,None if native is None else float(not native)])
    candidates=[blocked,opaque,ready,seo]
    for i,(name,value) in enumerate(zip(['Access/policy-blocked (plan WAF-Walled)','JS-Opaque','Agent-Ready','SEO-Solid, Agent-Passive'],candidates)):
        if value==1:
            return name if all(x==0 for x in candidates[:i]) else 'Unclassified: preceding criteria unknown'
    return 'Other observed HTTP failure' if row.access_http==0 else 'Unclassified: incomplete or uncovered criteria'

bundle=Path(os.environ['ARO_INPUT_BUNDLE']).resolve() if os.environ.get('ARO_INPUT_BUNDLE') else None
page_metrics=pd.read_csv((bundle/'pages' if bundle else ROOT/'expanded_audit/runs/pages_full_v2')/'page_metrics.csv')
data=data.merge(page_metrics[['page_id','page.http.status','page.http.state','page.rendered_schema_any_format_present']].rename(
                columns={'page.http.status':'http_status','page.http.state':'http_state','page.rendered_schema_any_format_present':'any_schema_markup'}),on='page_id',validate='one_to_one')
if 'recovered_any_schema_markup' in data:
    data['any_schema_markup']=data.any_schema_markup.fillna(data.recovered_any_schema_markup)
if 'recovery_http_status' in data:
    recovered_status=data.http_status.isna() & data.recovery_http_status.notna()
    data.loc[recovered_status,'http_status']=data.loc[recovered_status,'recovery_http_status']
    data.loc[recovered_status,'http_state']=data.loc[recovered_status,'recovery_http_state']
data['archetype']=data.apply(archetype,axis=1)
data.to_csv(OUT/'composite_url_scores.csv',index=False)
program=read('program_analysis_data.csv')
new_cols=[c for c in data.columns if c not in program.columns or c=='page_id']
program=program.merge(data[new_cols],on='page_id',how='left',validate='many_to_one')
program['tier_group']=pd.Categorical(program.tier,categories=TIERS)
program.to_csv(OUT/'composite_program_scores.csv',index=False)

summary=[]
variables=['strict_composite','coverage_qualified_composite']+[k+'_score' for k in domain_keys]
for unit,df in [('Listed URL',data),('Program record',program)]:
    for metric in variables:
        desc=describe(df[metric]);ci=bootstrap(df,[metric],lambda a:np.median(a[:,0])) if unit=='Listed URL' else (None,None)
        summary.append(dict(unit=unit,metric=metric,frame_n=len(df),missing_n=len(df)-desc['n'],**desc,
                            median_ci_low=ci[0],median_ci_high=ci[1]))
pd.DataFrame(summary).to_csv(OUT/'composite_summary.csv',index=False)
component_summary=[]
for key,(domain,weight) in WEIGHTS.items():
    s=data[key].dropna()
    component_summary.append(dict(component=key,domain=domain,max_points=weight,observed_n=len(s),
                                  unavailable_n=len(data)-len(s),mean_fraction=s.mean(),
                                  fully_met_n=int(s.eq(1).sum()),zero_n=int(s.eq(0).sum())))
pd.DataFrame(component_summary).to_csv(OUT/'composite_component_coverage.csv',index=False)
strata=[]
for covariate in ['tier','coc_category','rural_indicator','safety_net_indicator','census_region','edge_signal']:
    for level,g in program.groupby(covariate,dropna=False,observed=True):
        for metric in variables+['functional_accessibility']:
            strata.append(dict(covariate=covariate,level=str(level),metric=metric,program_n=len(g),
                               clusters=g.cluster_id.nunique(),**describe(g[metric])))
pd.DataFrame(strata).to_csv(OUT/'composite_strata.csv',index=False)
functional=[]
for unit,df in [('Listed URL',data),('Program record',program)]:
    for name in ['functional_accessibility','functional_user_fetcher_sensitivity']:
        s=df[name].dropna();functional.append(dict(unit=unit,endpoint=name,frame_n=len(df),observed_n=len(s),
                                                  pass_n=int(s.sum()),unknown_n=len(df)-len(s),pass_rate=s.mean()))
pd.DataFrame(functional).to_csv(OUT/'composite_functional_accessibility.csv',index=False)
classification=data.archetype.value_counts().rename_axis('archetype').reset_index(name='listed_url_n')
classification.to_csv(OUT/'composite_archetypes.csv',index=False)

correlations=[]
unique=data.sort_values('page_id').dropna(subset=['normalized_request_url']).drop_duplicates('normalized_request_url')
for x,y in [('strict_composite','lh_accessibility'),('strict_composite','lh_agentic'),('strict_composite','cf_content'),
             ('coverage_qualified_composite','lh_accessibility'),('strict_composite','no_protocol_manifest_composite'),
             ('strict_composite','all_semantics_required_composite'),('strict_composite','same_navigation_composite')]:
    pairs=unique.dropna(subset=[x,y]);rho=None;ci=(None,None)
    if len(pairs)>=5 and pairs[x].nunique()>1 and pairs[y].nunique()>1:
        rho=stats.spearmanr(pairs[x],pairs[y]).statistic
        ci=bootstrap(pairs,[x,y],lambda a:stats.spearmanr(a[:,0],a[:,1]).statistic)
    correlations.append(dict(x=x,y=y,n=len(pairs),clusters=pairs.cluster_id.nunique(),rho=rho,ci_low=ci[0],ci_high=ci[1]))
pd.DataFrame(correlations).to_csv(OUT/'composite_correlations.csv',index=False)
sens=[]
for metric in ['strict_composite','no_protocol_manifest_composite','all_semantics_required_composite','same_navigation_composite']:
    same=data.dropna(subset=['strict_composite',metric]);sens.append(dict(analysis=metric,**describe(same[metric]),
                      mean_change_vs_strict=(same[metric]-same.strict_composite).mean(),
                      max_absolute_change=(same[metric]-same.strict_composite).abs().max()))
for ceiling in [8192,32768,131072]:
    subset=data[data.strict_composite.notna()].copy()
    changed=np.where(subset.llms_estimated_tokens.notna(),(subset.llms_estimated_tokens.le(ceiling)&subset.llms_estimated_tokens.gt(0)).astype(float),subset.llms_within_ceiling)
    alt=subset.strict_composite+5*(changed-subset.llms_within_ceiling)
    sens.append(dict(analysis=f'llms_estimated_token_ceiling_{ceiling}',**describe(alt),mean_change_vs_strict=(alt-subset.strict_composite).mean(),max_absolute_change=(alt-subset.strict_composite).abs().max()))
pd.DataFrame(sens).to_csv(OUT/'composite_sensitivities.csv',index=False)

model_rows=[];model_inventory=[]
base='C(tier_group, Treatment(reference="nci")) + rural_indicator + safety_net_indicator + path_or_query + institutional_subdomain'
for outcome,family in [('strict_composite','Clustered OLS'),('strict_composite','MixedLM'),
                       ('coverage_qualified_composite','Clustered OLS'),('functional_accessibility','Binomial GLM')]:
    df=program[program.tier.isin(TIERS)].copy()
    # Server-header signal is detection, not verified WAF presence or absence.
    df['edge_group']=df.edge_signal.map(lambda x:'cloudflare' if x=='cloudflare' else 'other_or_not_detected' if isinstance(x,str) else np.nan)
    needed=[outcome,'rural_indicator','safety_net_indicator','path_or_query','institutional_subdomain','edge_group']
    df=df.dropna(subset=needed)
    formula=outcome+' ~ '+base
    if df.edge_group.nunique()>1:formula+=' + C(edge_group)'
    entry=dict(outcome=outcome,model=family,program_n=len(df),clusters=df.cluster_id.nunique(),formula=formula)
    try:
        if len(df)<30 or df.cluster_id.nunique()<15:raise ValueError('Fewer than 30 complete programs or 15 clusters')
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            if family=='MixedLM':
                # Supplied registrable-domain mapping is used only where it matches the observed origin.
                good=df.apply(lambda x:isinstance(x.mapped_domain,str) and isinstance(x.effective_origin,str) and
                               (x.effective_origin.split('://',1)[1].split(':',1)[0]==x.mapped_domain or x.effective_origin.split('://',1)[1].split(':',1)[0].endswith('.'+x.mapped_domain)),axis=1)
                df=df[good].copy();counts=df.groupby('mapped_domain').size()
                if (counts>1).sum()<5:raise ValueError('Insufficient repeated observations within domains for random-intercept estimation')
                model=smf.mixedlm(formula,df,groups=df.mapped_domain)
                fit=model.fit(reml=True,method='powell',maxiter=300,disp=False)
                if not fit.converged:raise ValueError('Random-intercept model did not converge')
                params=fit.fe_params;ses=fit.bse_fe;pvals=fit.pvalues.loc[params.index];ci=fit.conf_int().loc[params.index]
                entry.update(random_intercept_variance=float(fit.cov_re.iloc[0,0]),residual_variance=float(fit.scale),
                             program_n=len(df),clusters=df.mapped_domain.nunique(),converged=True)
            elif family=='Clustered OLS':
                fit=smf.ols(formula,df).fit(cov_type='cluster',cov_kwds={'groups':df.cluster_id,'use_correction':True},use_t=True)
                params=fit.params;ses=fit.bse;pvals=fit.pvalues;ci=fit.conf_int()
            else:
                fit=smf.glm(formula,df,family=sm.families.Binomial()).fit(cov_type='cluster',cov_kwds={'groups':df.cluster_id,'use_correction':True})
                if not fit.converged or fit.params.abs().max()>15:raise ValueError('Separation/nonconvergence')
                params=fit.params;ses=fit.bse;pvals=fit.pvalues;ci=fit.conf_int()
            if np.linalg.matrix_rank(fit.model.exog)<fit.model.exog.shape[1]:raise ValueError('Rank-deficient design')
            if not np.isfinite(ses).all():raise ValueError('Nonfinite model standard errors')
            terms=[x for x in params.index if x!='Intercept'];q=dict(zip(terms,multipletests(pvals.loc[terms],method='fdr_bh')[1]))
            for term in params.index:
                logistic=family=='Binomial GLM';func=np.exp if logistic else lambda x:x
                model_rows.append(dict(outcome=outcome,model=family,term=term,estimate=func(params[term]),
                        ci_low=func(ci.loc[term,0]),ci_high=func(ci.loc[term,1]),p_value=pvals[term],q_value=q.get(term),
                        unit='Odds ratio' if logistic else 'Composite points',program_n=len(df),clusters=entry['clusters']))
            entry.update(status='estimated',warnings=sorted(set(str(x.message) for x in caught)))
    except Exception as e:entry.update(status='not estimated',reason=str(e))
    model_inventory.append(entry)
pd.DataFrame(model_rows).to_csv(OUT/'composite_models.csv',index=False);dump('composite_model_inventory.json',model_inventory)

domain_means=program.dropna(subset=['mapped_domain']).groupby('mapped_domain')[['strict_composite','coverage_qualified_composite','functional_accessibility']].mean()
domain_means.to_csv(OUT/'composite_equal_domain_scores.csv')
domain_sensitivity=[dict(metric=k,**describe(domain_means[k])) for k in domain_means]
dump('composite_results.json',dict(summary=summary,component_coverage=component_summary,functional=functional,
     correlations=correlations,sensitivities=sens,model_inventory=model_inventory,equal_domain_summary=domain_sensitivity,
     archetypes=classification.to_dict('records'),bounds=dict(mean_observed_points=data.observed_points.mean(),
         median_observed_points=data.observed_points.median(),median_lower=data.lower_bound.median(),median_upper=data.upper_bound.median()),
     bootstrap_repetitions=B,seed=SEED,status='Exploratory post-collection operationalization',
     measurement_sha256=hashlib.sha256((OUT/'composite_measurements.csv').read_bytes()).hexdigest(),
     analysis_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
print(json.dumps(clean(dict(strict=describe(data.strict_composite),qualified=describe(data.coverage_qualified_composite),
                            functional=functional,models=model_inventory)),indent=2))

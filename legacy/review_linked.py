"""Independent read-only review of supplied study and corrected research tables."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import statsmodels.formula.api as smf

ROOT=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_data')
OUT=Path(__file__).parent/'analysis'
TIERS=['nci','academic','large_community','small_community']

def describe(x):
    x=x.dropna()
    return {'n':len(x),'mean':float(x.mean()) if len(x) else None,'median':float(x.median()) if len(x) else None}

def metric(g):
    return dict(n=len(g),websites=g.origin_id.nunique(),clusters=g.cluster_id.nunique(),
        cf=describe(g.cf_content_site_score),lh=describe(g.lh_agentic_fraction),a11y=describe(g.lh_accessibility),
        h4_n=int(g.in_h4_population.sum()),h4_events=int(g.loc[g.in_h4_population,'h4'].sum()),
        h4_rate=float(g.loc[g.in_h4_population,'h4'].mean()),
        both=int(g.both_read.sum()),neither=int(g.neither_read.sum()),
        cf_read=int(g.cf_read.sum()),lh_read=int(g.lh_read.sum()))

def model(d,y,formula):
    variables=[y,'tier_score','cluster_id']
    sub=d.dropna(subset=variables).copy()
    fit=smf.ols(formula,data=sub,missing='drop').fit()
    used=sub.loc[fit.model.data.row_labels]
    robust=fit.get_robustcov_results(cov_type='cluster',groups=used.cluster_id)
    names=fit.model.exog_names
    return dict(n=len(used),clusters=used.cluster_id.nunique(),formula=formula,
        coefficients={k:{'coef':float(robust.params[i]),'se':float(robust.bse[i]),'p':float(robust.pvalues[i]),'ci':robust.conf_int()[i].tolist()} for i,k in enumerate(names)})

report={}
for version in ['study_dataset','corrected_dataset']:
    p=ROOT/version
    w=pd.read_csv(p/'websites.csv');h=pd.read_csv(p/'hospitals.csv',dtype={'ccn':str})
    assert not w.origin_id.duplicated().any()
    assert not h.hospital_id.duplicated().any()
    assert h.origin_id.dropna().isin(w.origin_id).all()
    active=w[w.origin_id.isin(h.origin_id)]
    d=h.merge(w.drop(columns=['website']),on='origin_id',how='left',validate='many_to_one')
    for c in ['robots_refuses_named_ai','robots_refuses_star_only','robots_refuses_training_only','edge_block_confirmed','cf_scanner_blocked','cf_score_missing','cf_pre_a3_scanner_blocked','lh_challenge_passed']:
        d[c]=d[c].fillna(False).astype(bool)
    d['h4']=d.robots_refuses_named_ai|d.robots_refuses_star_only|d.edge_block_confirmed
    d['cf_read']=d.cf_scan_status.eq('ok') & ~d.cf_scanner_blocked
    d['lh_read']=d.lh_outcome.eq('measured')
    d['both_read']=d.cf_read & d.lh_read
    d['neither_read']=~d.cf_read & ~d.lh_read
    d['cf_only']=d.cf_read & ~d.lh_read
    d['lh_only']=~d.cf_read & d.lh_read
    d['checker_only_confirmation']=d.edge_block_confirmed & d.edge_block_cf_source.eq('cloudflare_checker') & ~d.edge_block_tool.fillna('').str.contains('lighthouse')
    d['h4_without_checker_only']=d.robots_refuses_named_ai|d.robots_refuses_star_only|(d.edge_block_confirmed & ~d.checker_only_confirmation)
    a=d[d.tier.isin(TIERS)].copy()
    b=a[a.in_h4_population]
    r={'hospitals':len(h),'websites_exported':len(w),'websites_active':len(active),'modeled_hospitals':len(a),
       'modeled_clusters':a.cluster_id.nunique(),'overall':metric(a),
       'tier':{t:metric(g) for t,g in a.groupby('tier')},
       'rural':{str(t):metric(g) for t,g in a.groupby('rural',dropna=False)},
       'safety_net':{str(t):metric(g) for t,g in a.groupby('safety_net',dropna=False)}}
    r['h4_components']={'named':int(b.robots_refuses_named_ai.sum()),'star':int(b.robots_refuses_star_only.sum()),
        'edge':int(b.edge_block_confirmed.sum()),'union':int(b.h4.sum()),
        'checker_only_confirmed':int(b.checker_only_confirmation.sum()),'union_without_checker_only':int(b.h4_without_checker_only.sum()),
        'h4_on_lh_measured':int((b.h4 & b.lh_read).sum()),'h4_on_lh_unmeasured':int((b.h4 & ~b.lh_read).sum()),
        'confirmed_tools':b.loc[b.edge_block_confirmed,'edge_block_tool'].value_counts().to_dict(),
        'confirmed_sources':b.loc[b.edge_block_confirmed,'edge_block_cf_source'].value_counts(dropna=False).to_dict()}
    r['readability']={c:int(a[c].sum()) for c in ['both_read','cf_only','lh_only','neither_read']}
    r['active_website_readability']={'cf':int((active.cf_scan_status.eq('ok') & ~active.cf_scanner_blocked).sum()),'lh':int(active.lh_outcome.eq('measured').sum())}
    r['active_website_flags']={c:int(active[c].sum()) for c in ['robots_refuses_named_ai','robots_refuses_star_only','robots_refuses_training_only','edge_block_confirmed','cf_scanner_blocked','cf_score_missing','lh_challenge_passed']}
    r['h4_websites']=dict(n=len(active),population=int((active.cf_scan_status.eq('ok')).sum()),events=int((active.robots_refuses_named_ai|active.robots_refuses_star_only|active.edge_block_confirmed).sum()))
    pairs=active[['cf_content_site_score','lh_agentic_fraction']].dropna()
    r['tool_correlation']={'n':len(pairs),'rho':float(spearmanr(pairs.cf_content_site_score,pairs.lh_agentic_fraction).statistic)}
    checks=['cf_h1_robotsTxt','cf_h1_sitemap','cf_h1_linkHeaders','cf_h1_markdownNegotiation']
    v=active.loc[active.origin_id.isin(a.origin_id),['site_id']+checks].dropna(subset=checks).copy()
    v[checks]=v[checks].astype(float)
    # H1 uses the four comparison tiers and equal weights per registrable domain.
    v=v.groupby('site_id')[checks].mean()
    r['h1']={'n':len(v),'mean':float(v.mean(axis=1).mean()),'per_check':v.mean().to_dict()}
    r['h4_cluster_concentration']={'events_by_cluster_top10':b.groupby('cluster_id').h4.agg(['sum','size']).sort_values('sum',ascending=False).head(10).to_dict('index'),
        'clusters_with_events':int(b.groupby('cluster_id').h4.any().sum()),'clusters_total':b.cluster_id.nunique()}
    r['covariates_missing']={c:int(a[c].isna().sum()) for c in ['ccn','rural','safety_net','beds','ownership']}
    r['exploratory_models']={}
    a['log_beds']=np.log(a.beds.where(a.beds>0))
    for y in ['cf_content_site_score','lh_agentic_fraction']:
        r['exploratory_models'][y]=model(a,y,y+' ~ tier_score')
        r['exploratory_models'][y+'_adjusted']=model(a,y,y+' ~ tier_score + rural + safety_net + log_beds + C(ownership)')
    report[version]=r

old=pd.read_csv(ROOT/'study_dataset'/'hospitals.csv')
new=pd.read_csv(ROOT/'corrected_dataset'/'hospitals.csv')
change=old[['hospital_id','origin_id','tier']].merge(new[['hospital_id','origin_id']],on='hospital_id',suffixes=('_old','_new'))
change['changed']=change.origin_id_old.fillna('').ne(change.origin_id_new.fillna(''))
report['address_changes']={'n_hospitals_changed':int(change.changed.sum()),'by_tier':change.groupby('tier').changed.sum().to_dict(),
    'old_origins':change.loc[change.changed,'origin_id_old'].nunique(),'new_origins':change.loc[change.changed,'origin_id_new'].nunique()}
rel=pd.read_csv(ROOT/'study_dataset'/'reliability_pairs.csv')
report['reliability']={}
for pre in ['cf','lh']:
    cols=['cf_first_score','cf_rerun_score'] if pre=='cf' else ['lh_first_fraction','lh_rerun_fraction']
    p=rel[cols].dropna();x,y=p[cols[0]],p[cols[1]]
    report['reliability'][pre]={'n':len(p),'rho':float(spearmanr(x,y).statistic),'unchanged':int(x.eq(y).sum()),'mean_absolute_change':float(abs(x-y).mean())}
bench=pd.read_csv(ROOT/'study_dataset'/'radar_benchmark.csv')
report['benchmark']={cat:float(bench.loc[(bench.date=='2026-11-16') & (bench.category==cat) & bench.check_id.isin([c.removeprefix('cf_h1_') for c in checks]),'pass_rate'].mean()) for cat in bench.category.unique()}
(OUT/'linked_review.json').write_text(json.dumps(report,indent=2,default=str))
for k,v in report.items():
    print('\n'+k,json.dumps(v,indent=2,default=str))

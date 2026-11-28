"""Create the research figures, HTML results report and workbook inputs offline."""
import base64
import html
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get('ARO_ANALYSIS_OUT', ROOT / 'outputs/analysis_2026_11_28')).resolve()
r = json.loads((OUT/'results.json').read_text())
def read(n): return pd.read_csv(OUT/n)
urls, programs = read('url_analysis_data.csv'), read('program_analysis_data.csv')
scores, correlations = read('score_summary.csv'), read('correlations.csv')
components, models = read('page_components.csv'), read('clustered_models.csv')
strata, cf, audits = read('program_strata.csv'), read('cloudflare_check_summary.csv'), read('lighthouse_audit_results.csv')
TIERS = ['nci','academic','large_community','small_community']
LABELS = ['NCI','Academic','Large community','Small community']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'svg.fonttype':'none','savefig.facecolor':'white'})
NAVY, BLUE, ORANGE, GRAY = '#263D53', '#3776A1', '#C0783B', '#CFD7DE'

def savefig(fig, name):
    fig.savefig(OUT/(name+'.png'),dpi=200,bbox_inches='tight')
    fig.savefig(OUT/(name+'.svg'),bbox_inches='tight')
    plt.close(fig)

fig, ax = plt.subplots(2,2,figsize=(12,8.6))
n = [int(urls.browser_measured.sum()),int(urls.lh_agentic.notna().sum()),int(urls.cf_content.notna().sum())]
ax[0,0].barh(['Browser measurement','Lighthouse score','Cloudflare profile score'],n,color=BLUE)
ax[0,0].invert_yaxis(); ax[0,0].set_xlim(0,1204); ax[0,0].set_xlabel('Listed URL targets (frame n = 1,204)')
for i,x in enumerate(n): ax[0,0].text(x+12,i,str(x),va='center')
ax[0,0].set_title('A. Usable observations',loc='left',fontweight='bold')
for field, label, color in [('lh_agentic','Lighthouse agentic',BLUE),('cf_content','Cloudflare profile',ORANGE)]:
    a=urls[field].dropna()
    ax[0,1].hist(a,bins=np.arange(0,106,5),histtype='step',linewidth=2,label=f'{label} (n={len(a)})',color=color)
ax[0,1].set_xlabel('Score (0–100; distinct algorithms)');ax[0,1].set_ylabel('Listed URL targets')
ax[0,1].legend(frameon=False,fontsize=9);ax[0,1].set_title('B. Score distributions',loc='left',fontweight='bold')
coverage=urls.initial_coverage.dropna()
ax[1,0].hist(coverage,bins=np.arange(0,106,5),color=BLUE)
ax[1,0].axvline(50,color=ORANGE,linestyle='--',linewidth=1.5)
ax[1,0].set_xlabel('Rendered main-text tokens found in initial HTML (%)')
ax[1,0].set_ylabel('Listed URL targets');ax[1,0].set_title(f'C. Same-navigation content exposure (n={len(coverage)})',loc='left',fontweight='bold')
pairs=urls.dropna(subset=['normalized_request_url','lh_agentic','cf_content']).drop_duplicates('normalized_request_url')
hb=ax[1,1].hexbin(pairs.lh_agentic,pairs.cf_content,gridsize=20,mincnt=1,cmap='Blues',extent=(0,100,0,100))
fig.colorbar(hb,ax=ax[1,1],label='Addresses per hexagon',shrink=.7)
c=correlations[(correlations.analysis=='All waves') & correlations.x.str.startswith('Lighthouse agentic') & correlations.y.str.startswith('Cloudflare')].iloc[0]
ax[1,1].text(.04,.95,f"Spearman ρ = {c.rho:.2f}\n95% cluster CI {c.ci_low:.2f} to {c.ci_high:.2f}\nn = {int(c.n)} unique addresses",transform=ax[1,1].transAxes,va='top')
ax[1,1].set_xlabel('Lighthouse agentic category (0–100)');ax[1,1].set_ylabel('Cloudflare seven-check profile (0–100)')
ax[1,1].set_title('D. Association between vendor scores',loc='left',fontweight='bold')
fig.tight_layout(pad=2.3)
savefig(fig,'figure_1_measurements')

fig, ax=plt.subplots(1,2,figsize=(12,5.4))
for axis,field,title,color in zip(ax,['lh_agentic','cf_content'],['Lighthouse agentic category','Cloudflare seven-check profile'],[BLUE,ORANGE]):
    samples=[programs.loc[programs.tier.eq(t),field].dropna() for t in TIERS]
    parts=axis.violinplot(samples,showmedians=True,showextrema=False)
    for body in parts['bodies']:body.set_facecolor(color);body.set_alpha(.35)
    parts['cmedians'].set_color(NAVY)
    axis.set_xticks(range(1,5),[f'{l.replace(" ", chr(10))}\nn={len(s)}' for l,s in zip(LABELS,samples)],fontsize=9)
    axis.set_ylim(-3,104);axis.set_ylabel('Score (0–100)');axis.set_title(title,fontweight='bold')
fig.text(.5,.015,'Program-weighted descriptions. Programs sharing an address inherit the same observation; model uncertainty is clustered.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.06,1,1),pad=2)
savefig(fig,'figure_2_institutional_scores')

terms=['C(tier_group, Treatment(reference="nci"))[T.academic]',
       'C(tier_group, Treatment(reference="nci"))[T.large_community]',
       'C(tier_group, Treatment(reference="nci"))[T.small_community]',
       'rural_indicator','safety_net_indicator','path_or_query','institutional_subdomain']
term_labels=['Academic vs NCI','Large community vs NCI','Small community vs NCI',
             'Rural (RUCA)','Safety-net','Listed path/query','Institutional subdomain']
fig,ax=plt.subplots(1,2,figsize=(12,5.5),sharey=True)
for axis,outcome,title,color in zip(ax,['lh_agentic','cf_content'],['Lighthouse agentic category','Cloudflare seven-check profile'],[BLUE,ORANGE]):
    m=models[(models.outcome==outcome)&(models.analysis=='Adjusted')].set_index('term').loc[terms]
    y=np.arange(len(m))
    axis.errorbar(m.estimate,y,xerr=[m.estimate-m.ci_low,m.ci_high-m.estimate],fmt='o',color=color,capsize=3)
    axis.axvline(0,color=GRAY,linewidth=1)
    axis.set_yticks(y,term_labels);axis.set_xlabel('Adjusted score-point difference (95% cluster-robust CI)')
    axis.set_title(f"{title}\n{int(m.program_n.iloc[0])} programs, {int(m.clusters.iloc[0])} clusters",fontsize=11)
ax[0].invert_yaxis()
fig.text(.5,.015,'Models include collection wave. Complete cases in the four comparison tiers. Associations are exploratory.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.05,1,1),pad=2)
savefig(fig,'figure_3_adjusted_associations')

def f(x,d=1): return 'Unavailable' if pd.isna(x) else f'{x:,.{d}f}'
def fmt_p(x): return '<0.001' if x<.001 else f'{x:.3f}'
def table(data, columns, labels=None, formats=None):
    data=data[columns].copy()
    for key,func in (formats or {}).items():data[key]=data[key].map(func)
    data.columns=labels or columns
    return data.to_html(index=False,escape=True,na_rep='Unavailable',border=0,classes='data')
def image(name):
    encoded=base64.b64encode((OUT/name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{encoded}" alt="{html.escape(name)}">'

main=scores[scores.unit.eq('Listed URL')]
cohort=r['cohort']
endpoint=pd.DataFrame(r['endpoint_status'])
joint={m['outcome']:m['joint_tier_p'] for m in r['model_inventory'] if m['analysis']=='Adjusted' and m['status']=='estimated'}
primary_corr=correlations[correlations.analysis.eq('All waves')]
tier=strata[strata.covariate.eq('tier') & strata.metric.str.contains('category|profile',regex=True)]
component=components[components.stratum.eq('All listed URLs')]
selected_checks=cf[cf.check_id.isin(['robotsTxt','sitemap','robotsTxtAiRules','contentSignals','linkHeaders','markdownNegotiation','mcpServerCard','webMcp'])]
selected_audits=audits[audits.audit_id.isin(['agent-accessibility-tree','cumulative-layout-shift','link-name','button-name','label','llms-txt','ard-schema'])]
adjusted=models[(models.analysis=='Adjusted') & models.outcome.isin(['lh_agentic','cf_content']) & models.term.ne('Intercept')].copy()
def clean_term(s):
    lookup=dict(zip(terms,term_labels));lookup.update({'C(lh_wave)[T.historical]':'Historical vs current wave','C(cf_wave)[T.historical]':'Historical vs current wave'})
    return lookup.get(s,s)
adjusted['term']=adjusted.term.map(clean_term)
model_samples=pd.DataFrame([{k:v for k,v in x.items() if k in ['outcome','model','analysis','candidate_program_n','complete_case_n','excluded_n','clusters','joint_tier_p','status']} for x in r['model_inventory']])
model_samples.to_csv(OUT/'model_samples.csv',index=False)
methods=[
 'Analysis performed November 28, 2026 (America/Chicago), using saved measurements only. No website, Lighthouse or Cloudflare requests were repeated.',
 'The frame contains 1,366 CoC records and 8 additional NCI-only records. All 1,374 are retained in descriptive tables. The comparative subset uses the existing four study tiers (1,287 records); descriptive-only and unclassified rows are excluded from those models.',
 'Page features use 1,204 exact listed URL strings. Vendor correlations deduplicate to 1,180 valid normalized submitted addresses, preserving path/query and removing fragments. Six malformed or embedded-credential targets were not requested. Eighteen additional valid spellings are aliases, not new observations.',
 'Scores are usable-report summaries: 925 listed-target Lighthouse scores and 620 fully determinate Cloudflare profiles. Cloudflare has 712 successful 2xx target reports, but some lack a determinate seven-check profile. Failed or unavailable scores remain missing. Feature prevalence uses observed-variable denominators; no failure is imputed as a missing feature.',
 'The Cloudflare seven-check Content Site profile combines page and origin/domain checks. A shared origin convention is not an independent landing-page feature. Lighthouse category scores, accessibility scores, individual audits and Cloudflare profiles measure different constructs and are not calibrated to one another.',
 'The Lighthouse summary outcome is its official weighted agentic category score, not the original study’s unweighted applicable-audit pass fraction. The original median-over-repeat CLS and new single-navigation CLS are not pooled into a reconstructed original pass fraction. Individual applicable audit pass counts remain available separately.',
 'Same-navigation token coverage is multiset overlap of initial HTML and rendered main text, requiring at least 50 rendered tokens. It is distinct from raw/rendered text-length ratio and from separate HTTP-client coverage. A high ratio does not validate clinical content, destination identity or patient-task success.',
 'The HTTP + text exposure proxy requires raw HTTP 200 and browser 200, measured HTML in both clients, matching final URLs, and at least 50% separate-HTTP rendered-token coverage. An observed non-200 is a negative observation; unresolved transport/extraction/matching failures remain unknown. This proxy does not incorporate exact-path bot permission and is not the planned Functional Agent Accessibility endpoint.',
 'Cluster bootstrap percentile intervals use 2,000 replicates with seed 20261128. Clusters are supplied IDs grouping shared websites or registrable domains; they are not independently verified corporate ownership. Vendor Spearman correlations use unique submitted addresses with complete pairs and bootstrap the clusters, not individual hospitals.',
 'OLS models of the separate 0–100 vendor scores and binomial GLMs of browser measurement success and the limited HTTP/content proxy use complete cases, categorical tier (NCI reference), RUCA rurality, safety-net, path/query presence and subdomain syntax. Vendor models also include historical/current wave. Standard errors cluster by supplied cluster_id with finite-sample correction. OLS uses a t reference with cluster degrees of freedom; GLM inference is asymptotic normal.',
 'Benjamini–Hochberg q values control the predictor family within each model, excluding the intercept. Sensitivity models are exploratory, not an additional confirmatory family. Joint tier Wald tests replace unclustered hospital-level rank/chi-square tests that would treat inherited site scores as independent.',
 'Sensitivity analyses add log beds and ownership, restrict vendor observations to the current wave, exclude automated destination-review flags, and give each mapped registrable domain one vote by first averaging its linked program observations. The domain sensitivity is descriptive, not a random-intercept model. Correlations are also repeated for matching final vendor URLs and after identity-flag exclusion.',
 'Historical observations were reused exactly as collected (November 18–19 UTC); missing-address vendor reports were collected November 27–28 UTC. Technical page observations are November 27 UTC. New-only samples are selected by prior URL coverage and cannot estimate longitudinal change. Review flags can include legitimate rebrands and can miss unrelated same-domain content.',
 'The standalone four-domain composite, exact functional endpoint, intent classification, archetypes, RUCC/SVI models, cross-sector comparisons and manual-validation kappa are not estimated. The supplied plan is a reference; its anticipated findings and IRB/exemption claims are not analysis evidence. No new composite, readiness cutoff or clinical validation is asserted.',
 'Source files and collection outputs are unchanged. Input hashes, software versions, deterministic analysis code, source joins, model sample counts, diagnostic warnings and verification results are included in the reproducibility package. Archived Radar rates provide historical component context only, with no pooled estimate or significance test.',
]

body=f'''<h1>CoC/NCI website audit: updated analysis</h1>
<p class="sub">November 28, 2026 · Saved listed-URL measurements · Separate scores and components</p>
<p>The completed dataset contains <strong>1,374 program records</strong> linked to <strong>1,204 listed URLs</strong>. These are listed addresses, including hospital roots and service subpages, rather than 1,204 manually verified cancer-program landing pages.</p>
<p>Median scores are <strong>50/100 for the Lighthouse agentic category</strong>, <strong>95/100 for Lighthouse accessibility</strong>, and <strong>43/100 for the Cloudflare seven-check profile</strong>. Those medians summarize different algorithms and usable-result samples; their numerical differences are not a calibrated readiness gap.</p>
<p>Lighthouse accessibility and agentic scores correlate moderately (ρ={primary_corr.iloc[0].rho:.2f}); Lighthouse and Cloudflare correlate weakly (ρ={primary_corr.iloc[1].rho:.2f}). Accessibility and agentic measures share some underlying page characteristics, so this association is not independent validation. Current-wave and destination-matching sensitivities retain the weak cross-vendor association.</p>
<p>Adjusted joint tier tests are p={fmt_p(joint['lh_agentic'])} for Lighthouse and p={fmt_p(joint['cf_content'])} for Cloudflare. The primary models do not provide clear evidence of tier, rurality or safety-net associations with either score. Wide intervals and complete-case selection preclude an equivalence or absence-of-disparity claim.</p>
<p>The Cloudflare joint tier result changes after excluding automated identity-review flags (p=0.018). This sensitivity finding is exploratory and shows that conclusions about institutional differences depend on destination-quality handling.</p>
<h2>Cohort and observation coverage</h2>
<p>{cohort['coc_records']:,} CoC records plus {cohort['nci_only_records']} NCI-only records; {cohort['modeled_tier_records']:,} records in the four comparison tiers. Seven program records have no listed URL. The mapped context comprises 690 origins across 668 registrable domains, with 681 supplied cluster IDs across all program records.</p>
{table(read('collection_outcomes.csv'),['tool','outcome','n','frame_n','rate'],['Tool','Outcome','Targets','Frame','Share'],{'rate':lambda x:f'{100*x:.1f}%'})}
<h2>Score and content summaries</h2>
<p>Intervals below are 95% cluster-bootstrap intervals for the median. Missing observations are retained in the frame and excluded from score calculations.</p>
{table(main,['metric','n','missing_n','median','q1','q3','median_ci_low','median_ci_high'],['Measure','Observed','Missing','Median','Q1','Q3','Median CI low','Median CI high'],{k:lambda x:f(x) for k in ['median','q1','q3','median_ci_low','median_ci_high']})}
{image('figure_1_measurements.png')}
<h2>Page components</h2>
{table(component,['measure','positive_n','observed_n','missing_n','rate'],['Component','Positive','Observed','Unavailable','Positive share'],{'rate':lambda x:f'{100*x:.1f}%'})}
<p>Of 896 targets with adequate rendered text, 818 (91.3%) expose at least half their rendered main-text tokens in initial HTML. Schema.org markup appears on 652/928 measured pages (70.3%); a medical entity in JSON-LD appears on 331/928 (35.7%). These are syntactic infrastructure observations, not verified completeness or accuracy of hospital information.</p>
<h2>Cloudflare and Lighthouse checks</h2>
<p>Cloudflare rows below use successful reports deduplicated by scan UUID. Neutral/error/unknown statuses are excluded from the pass/fail denominator. Origin/domain checks describe scan context. The separate origin-context CSV gives one latest report per effective-origin/check combination, which does not independently validate policy scope.</p>
{table(selected_checks,['check_id','scope','pass_n','determinate_n','neutral_n','pass_rate'],['Cloudflare check','Scope','Pass','Pass/fail denominator','Neutral','Pass share'],{'pass_rate':lambda x:'Unavailable' if pd.isna(x) else f'{100*x:.1f}%'})}
<p>Lighthouse audit results use one report per normalized submitted address. An audit marked not applicable is not an observed absence or failure. In particular, the llms.txt applicable-audit pass percentage is not website adoption prevalence. A pass here means an applicable audit score ≥0.9, separate from the official weighted category score.</p>
{table(selected_audits,['audit_id','scope','applicable_n','passed_n','pass_rate'],['Lighthouse audit','Scope','Applicable','Passed','Pass share'],{'pass_rate':lambda x:f'{100*x:.1f}%'})}
<h2>Institutional comparisons</h2>
{table(tier,['level','metric','program_n','n','median','q1','q3'],['Tier','Measure','Program frame','Observed programs','Median','Q1','Q3'],{k:lambda x:f(x) for k in ['median','q1','q3']})}
{image('figure_2_institutional_scores.png')}
<h2>Score alignment</h2>
{table(primary_corr,['x','y','n','clusters','rho','ci_low','ci_high'],['Measure 1','Measure 2','Unique addresses','Clusters','Spearman rho','CI low','CI high'],{k:lambda x:f(x,3) for k in ['rho','ci_low','ci_high']})}
<h2>Adjusted associations</h2>
<p>Complete-case models include four-tier category, RUCA rurality, safety-net status, path/query, subdomain syntax and collection wave. Standard errors cluster on supplied website/domain clusters. Score-point coefficients are associations, not causal effects. Full GLMs, missing-variable counts and all sensitivity coefficients are in the workbook and CSV package.</p>
{image('figure_3_adjusted_associations.png')}
{table(adjusted,['outcome','term','estimate','ci_low','ci_high','p_value','q_value','program_n','clusters'],['Outcome','Predictor','Difference','CI low','CI high','p','BH q','Programs','Clusters'],{k:lambda x:f(x,3) for k in ['estimate','ci_low','ci_high','p_value','q_value']})}
<h2>Model sample coverage and sensitivity tests</h2>
<p>Joint tests compare the three tier coefficients simultaneously. These are unadjusted exploratory p values; sensitivity findings do not replace the primary complete-case estimate.</p>
{table(model_samples,['outcome','analysis','candidate_program_n','complete_case_n','excluded_n','clusters','joint_tier_p'],['Outcome','Analysis','Candidate programs','Complete cases','Excluded','Clusters','Joint tier p'],{'joint_tier_p':fmt_p})}
<h2>Planned endpoints and limits</h2>
{table(endpoint,['endpoint','status','reason'],['Planned analysis','Status','Reason / available analysis'])}
<h2>Methods and reproducibility</h2><ol>'''+''.join('<li>'+html.escape(s)+'</li>' for s in methods)+'''</ol>
<p>Files: score_summary.csv, page_components.csv, collection_outcomes.csv, program_strata.csv, correlations.csv, clustered_models.csv, model_inventory.json, cloudflare_check_summary.csv, cloudflare_origin_context.csv, lighthouse_audit_results.csv, root_page_divergence.csv, equal_domain_summary.csv, radar_context.csv, planned_endpoint_status.csv, url_analysis_data.csv and program_analysis_data.csv.</p>'''
document='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Updated CoC/NCI website audit analysis</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#1e2d3b;max-width:1250px;margin:45px auto;padding:0 25px}h1{font-size:30px;line-height:1.2}h2{margin-top:42px;font-size:22px;border-bottom:1px solid #cfd7de;padding-bottom:7px}.sub{color:#5b6d7b}.data{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}.data th{text-align:left;background:#263d53;color:white;padding:10px}.data td{padding:9px;border-bottom:1px solid #e2e6e9;vertical-align:top}.data tr:nth-child(even){background:#f4f6f8}img{width:100%;height:auto;margin:20px 0}li{margin:12px 0}@media print{body{margin:0;max-width:none;font-size:10pt}.data{font-size:8pt}h2{break-after:avoid}tr,img{break-inside:avoid}a{color:inherit}}</style></head><body>'''+body+'</body></html>'
(OUT/'analysis_report.html').write_text(document)

def records(df):return json.loads(df.to_json(orient='records'))
workbook=dict(cohort=cohort,scores=records(main),components=records(component),
              strata=records(strata[strata.covariate.isin(['tier','rural','safety_net','listed_topology'])]),
              correlations=records(correlations),models=records(models.assign(term=models.term.map(clean_term))),
              endpoint_status=r['endpoint_status'],methods=methods,
              model_samples=records(model_samples),
              urls=records(urls),cloudflare=records(cf),lighthouse=records(audits))
(OUT/'workbook_inputs.json').write_text(json.dumps(workbook,indent=2,allow_nan=False))
print('Created three PNG/SVG figures, self-contained HTML report and workbook inputs.')

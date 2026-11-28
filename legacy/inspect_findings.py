"""Audit denominators, policy provenance and score interpretation; draw a figure."""
import json
import os
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
import numpy as np
from scipy import stats
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/agentready-matplotlib')
os.environ.setdefault('XDG_CACHE_HOME','/private/tmp/agentready-cache')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).parent
OUT=BASE/'analysis'
j=json.loads((OUT/'selected_fields.json').read_text())
l={k:v[0] for k,v in j['T0-2026-11-18']['lighthouse'].items()}
c={k:v[0] for k,v in j['T0-2026-11-18']['cloudflare'].items()}
m={k:v for k,v in l.items() if v['outcome']=='measured'}

def pct(n,d):return {'n':n,'denominator':d,'percent':100*n/d if d else None}
def rs(v):return (v['checks'].get('robotsTxtAiRules',{}).get('details') or {}).get('robotsStatus')
def corr(ids):
    a=[c[k]['level'] for k in ids];b=[m[k]['agentic'] for k in ids]
    s=stats.spearmanr(a,b)
    return {'n':len(ids),'rho':float(s.statistic)}

findings={}
findings['primary_technical_unit']={'requested_homepage_origins':len(l),'nonroot_requested':sum(urlparse(v['requested_url']).path not in ['', '/'] for v in l.values()),
    'unique_requested_hosts':len({urlparse(v['requested_url']).hostname for v in l.values()}),
    'unique_final_hosts_measured':len({urlparse(v['final_url']).hostname for v in m.values()}),
    'distinct_final_urls_measured':len({v['final_url'] for v in m.values()})}
findings['primary_first_attempt_outcomes']=dict(Counter(v['outcome'] for v in l.values()))
findings['lighthouse_errors']=dict(Counter((v['error'] or {}).get('code') for v in l.values() if v['outcome']=='error'))
findings['robots_status']=dict(Counter(str(rs(v)) for v in c.values()))
findings['policy_groups']={}
for label,bots in [('user_fetchers',['chatgpt-user','claude-user','perplexity-user']),('ai_search',['oai-searchbot','claude-searchbot','perplexitybot']),('training_subset',['gptbot','claudebot','google-extended','ccbot'])]:
    dis=[v for v in c.values() if any(v['bot_policies'].get(b,{}).get('effectiveAccess')=='disallowed' for b in bots)]
    explicit=[v for v in dis if rs(v)=='ok']
    findings['policy_groups'][label]={'bots':bots,'all_tool_disallowed':len(dis),'parsed_rule_disallowed':len(explicit),
        'bot_specific_rule_disallowed':sum(any(v['bot_policies'].get(b,{}).get('effectiveAccess')=='disallowed' and v['bot_policies'].get(b,{}).get('ruleSource')=='explicit' for b in bots) for v in explicit),
        'failure_based_disallowed':sum(rs(v) in ['networkError','serverError'] for v in dis),
        'parsed_rules_or_not_found_denominator':sum(rs(v) in ['ok','notFound'] for v in c.values()),
        'parsed_rules_denominator':sum(rs(v)=='ok' for v in c.values())}
findings['per_bot_parsed_rule_disallow']={b:sum(rs(v)=='ok' and v['bot_policies'].get(b,{}).get('effectiveAccess')=='disallowed' for v in c.values()) for b in ['gptbot','claudebot','google-extended','ccbot','chatgpt-user','claude-user','perplexity-user','oai-searchbot','claude-searchbot','perplexitybot']}
findings['tree_fail']=pct(sum(v['audits']['agent-accessibility-tree']['score']==0 for v in m.values()),len(m))
high=[v for v in m.values() if v['accessibility']>=.90]
findings['tree_fail_among_a11y_90plus']=pct(sum(v['audits']['agent-accessibility-tree']['score']==0 for v in high),len(high))
findings['two_component_score_only']=pct(sum(sum(w>0 for w in v['agentic_weights'].values())==2 for v in m.values()),len(m))
findings['agentic_perfect']=pct(sum(v['agentic']==1 for v in m.values()),len(m))
findings['perfect_scores_on_worker_flagged_pages']=[{'id':v['id'],'agentic':v['agentic'],'status':v['status'],'reason':v['edge_reasons'],
    'interpretation':'Raw report shows hospital page content following transient challenge; worker flag does not establish persistent blocking.'} for v in l.values() if v['edge_blocked'] and v['agentic']==1]
findings['cross_tool_rank_association']=corr([k for k in m if k in c and c[k]['level'] is not None])
findings['cross_tool_rank_association_cf_http200']=corr([k for k in m if k in c and str(c[k]['status'])=='200' and c[k]['level'] is not None])
findings['cf_levels_http200']=dict(Counter(str(v['level']) for v in c.values() if str(v['status'])=='200'))
findings['final_host_dedup_sensitivity']={}
for mode in ['final_url','host']:
    d={}
    for k,v in sorted(m.items()):
        d.setdefault(urlparse(v['final_url']).hostname if mode=='host' else v['final_url'],v)
    findings['final_host_dedup_sensitivity'][mode]=pct(sum(v['audits']['agent-accessibility-tree']['score']==0 for v in d.values()),len(d))
recovered={k:v for k,v in l.items() if v['edge_blocked'] and v['agentic']==1 and v['status']==200}
findings['including_four_hospital_pages_after_transient_challenges']={
    'measured_n':len(m)+len(recovered),'tree_fail_n':sum(v['audits']['agent-accessibility-tree']['score']==0 for v in list(m.values())+list(recovered.values())),
    'note':'Sensitivity only; requires formal adjudication of transient and persistent challenge definitions.'}
findings['tree_failure_descriptions']={}
for v in m.values():
    ds=v.get('agent_tree_details') or {}
    desc=set()
    for sec in ds.get('items',[]):
        for item in (sec.get('value') or {}).get('items',[]):
            if item.get('description'):desc.add(item['description'])
    for d in desc:findings['tree_failure_descriptions'][d]=findings['tree_failure_descriptions'].get(d,0)+1
findings['benchmark_2026_11_16']={}
raw=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw/T0-2026-11-18/radar')
bench={}
for group in ['all','Health_and_Fitness']:
    b=json.loads((raw/f'agent_readiness_2026-11-16_{group}.json').read_text())['result']
    d=b['meta']['successfulDomains'] if group=='all' else next(x['value'] for x in b['meta']['domainCategories'] if x['name']=='Health & Fitness')
    bench[group]={k:pct(int(v),d) for k,v in b['summary_0'].items()}
for check in ['robotsTxt','sitemap','markdownNegotiation','contentSignals','webMcp','mcpServerCard','apiCatalog']:
    vals=[v for v in c.values() if v['level'] is not None]
    reachable=[v for v in vals if str(v['status'])=='200']
    observed=[v for v in vals if v['checks'].get(check,{}).get('status') in ['pass','fail']]
    findings['benchmark_2026_11_16'][check]={
        'oncology_all_752':pct(sum(v['checks'].get(check,{}).get('status')=='pass' for v in c.values()),len(c)),
        'oncology_output_present':pct(sum(v['checks'].get(check,{}).get('status')=='pass' for v in vals),len(vals)),
        'oncology_http200':pct(sum(v['checks'].get(check,{}).get('status')=='pass' for v in reachable),len(reachable)),
        'oncology_check_pass_or_fail':pct(sum(v['checks'].get(check,{}).get('status')=='pass' for v in observed),len(observed)),
        'radar_health_fitness':bench['Health_and_Fitness'][check], 'radar_all':bench['all'][check]}
findings['repeat_sample_primary_outcomes']=dict(Counter(l[k]['outcome'] for k in j['T0-2026-11-18r']['lighthouse']))
# Compare rule outcomes in the targeted 24-hour Cloudflare rechecks.
rechecked={k:v for k,v in j['T0-2026-11-18']['cloudflare'].items() if len(v)>1}
findings['cf_rechecked_robots_transitions']=dict(Counter(str(rs(v[0]))+' -> '+str(rs(v[-1])) for v in rechecked.values()))
(OUT/'interpretation_checks.json').write_text(json.dumps(findings,indent=2))
print(json.dumps({k:v for k,v in findings.items() if k not in ['tree_failure_descriptions','benchmark_2026_11_16']},indent=2))
print('TOP TREE ISSUES',sorted(findings['tree_failure_descriptions'].items(),key=lambda x:-x[1])[:10])
print('BENCHMARK',json.dumps(findings['benchmark_2026_11_16'],indent=2))

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(1,3,figsize=(14,4.8),gridspec_kw={'width_ratios':[1,1.1,1.1]})
fig.suptitle('Cancer-care website audits reveal different kinds of readiness',x=.04,ha='left',fontsize=17,fontweight='bold')
ax=axs[0]
ns=[261,352];ax.bar(['Pass','Fail'],np.array(ns)/613*100,color=['#26847b','#d16a42'],width=.6)
for i,n in enumerate(ns):ax.text(i,n/613*100+2,f'{n}/613\n({n/613:.1%})',ha='center')
ax.set_ylim(0,80);ax.set_ylabel('% of measured homepages');ax.set_title('Accessibility tree audit',loc='left',fontweight='bold')
ax.text(.0,-.24,'Median general accessibility: 95/100\n435 pages scored ≥90; 181 still failed tree audit.',transform=ax.transAxes,fontsize=9,va='top')
ax=axs[1]
ax.barh(['Fetch failure','Parsed restriction'],[92,11],color=['#babdc5','#d16a42'],height=.55)
for i,n in enumerate([92,11]):ax.text(n+2,i,str(n),va='center')
ax.set_xlim(0,112);ax.set_xlabel('Number of website origins');ax.set_title('Why user fetchers were “disallowed”',loc='left',fontweight='bold',fontsize=11)
ax.text(0,-.24,'103 tool flags: 92 reflect unavailable robots.txt.\n11 reflect parsed rules for ≥1 of three fetchers.',transform=ax.transAxes,fontsize=9,va='top')
ax=axs[2]
ids=[k for k in m if k in c and c[k]['level'] is not None]
x=[c[k]['level'] for k in ids];y=[m[k]['agentic'] for k in ids]
counts=Counter(zip(x,y))
ax.scatter([k[0] for k in counts],[k[1] for k in counts],s=[v*9+9 for v in counts.values()],alpha=.50,c='#41769a',edgecolors='white',linewidth=.3)
ax.set_xticks([0,1,2],['Not ready','Basic web\npresence','Bot-aware']);ax.set_xlim(-.35,2.35);ax.set_ylim(-.03,1.08)
ax.set_ylabel('Lighthouse agentic category value');ax.set_title('Weak association between tools',loc='left',fontweight='bold')
ax.text(.40,.06,f'Spearman ρ = {findings["cross_tool_rank_association"]["rho"]:.2f}\nn = {len(ids)}; size shows count',transform=ax.transAxes,fontsize=9,bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
ax.text(0,-.24,'Within-tool reruns: Lighthouse ρ≈0.95;\nCloudflare level unchanged in 99/100.',transform=ax.transAxes,fontsize=9,va='top')
fig.text(.04,.015,'Primary wave: November 18–19, 2026. Attempt 1; errors and challenge pages excluded from measured scores. Technical signals, not task-completion results.',fontsize=8,color='#555555')
fig.subplots_adjust(left=.055,right=.98,top=.81,bottom=.26,wspace=.48)
fig.savefig(OUT/'readiness_story.png',dpi=200,facecolor='white')
fig.savefig(OUT/'readiness_story.pdf',facecolor='white')

"""Reconstruct technical findings from the supplied unedited scanner outputs.

Run: python3 analyze_raw.py [raw-folder]
Primary estimates use attempt 1, keep waves separate, and do not impute failures.
Derived files contain selected analysis fields, never raw request headers/cookies.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from scipy import stats

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw')
OUT = Path(__file__).parent / 'analysis'
OUT.mkdir(exist_ok=True)


def describe(values):
    x = np.asarray([v for v in values if v is not None], dtype=float)
    if not len(x):
        return {'n': 0}
    return dict(n=len(x), mean=float(x.mean()), sd=float(x.std(ddof=1)) if len(x)>1 else None,
                median=float(np.median(x)), q1=float(np.quantile(x, .25)), q3=float(np.quantile(x, .75)),
                min=float(x.min()), max=float(x.max()))


def correlation(x, y):
    pairs = [(a,b) for a,b in zip(x,y) if a is not None and b is not None]
    if len(pairs)<3:
        return {'n':len(pairs)}
    a,b = np.asarray(pairs).T
    if len(set(a))<2 or len(set(b))<2:
        return {'n':len(pairs),'rho':None}
    r=stats.spearmanr(a,b)
    return {'n':len(pairs),'rho':float(r.statistic),'p':float(r.pvalue)}


def compare(a, b, field):
    pairs = [(v.get(field),b[k].get(field)) for k,v in a.items() if k in b]
    pairs = [(x,y) for x,y in pairs if x is not None and y is not None]
    if not pairs:
        return {'n':0}
    x,y=np.asarray(pairs).T
    return dict(correlation(x,y), exact_agreement=float(np.mean(x==y)),
                absolute_change=describe(abs(x-y)), signed_change=describe(y-x))


def extract_wave(wave):
    w = ROOT/wave
    lh,cf={},{}
    for f in sorted((w/'lighthouse').glob('*.worker.json')):
        j=json.loads(f.read_text())
        key=f.name.split('.')[0]
        attempt=j.get('attempt',1)
        l=j.get('lhr') or {}
        row=dict(id=key, attempt=attempt, run_kind=j.get('run_kind'), outcome=j.get('outcome'),
                 error=j.get('error'), requested_url=j.get('requested_url'),
                 final_url=(j.get('page') or {}).get('final_url'),
                 title=(j.get('page') or {}).get('title'),
                 status=(j.get('main_document') or {}).get('status'),
                 edge_blocked=(j.get('edge') or {}).get('blocked'),
                 edge_reasons=(j.get('edge') or {}).get('reasons'),
                 navigation_chain=j.get('navigation_chain'),
                 agentic=(l.get('categories') or {}).get('agentic-browsing'),
                 accessibility=(l.get('categories') or {}).get('accessibility'),
                 cls=l.get('cls'), versions=j.get('versions'), started=j.get('started_utc'),
                 fetch_checks=j.get('fetch_checks'))
        report=f.with_name(f.name.replace('.worker.json','.json'))
        if report.exists():
            r=json.loads(report.read_text())
            row['audits']={k:{z:v.get(z) for z in ['score','scoreDisplayMode','numericValue','displayValue','title']} for k,v in r.get('audits',{}).items()}
            row['agentic_weights']={v['id']:v['weight'] for v in r.get('categories',{}).get('agentic-browsing',{}).get('auditRefs',[])}
            row['agent_tree_details']=r.get('audits',{}).get('agent-accessibility-tree',{}).get('details')
        lh.setdefault(key,[]).append(row)
    for f in sorted((w/'cloudflare').glob('*.json')):
        key=f.name.split('_a')[0]
        attempt=int(f.stem.rsplit('_a',1)[1])
        j=json.loads(f.read_text())
        ar=j.get('meta',{}).get('processors',{}).get('agentReadiness') or {}
        checks={k:v for g in ar.get('checks',{}).values() for k,v in g.items()}
        row=dict(id=key,attempt=attempt,level=ar.get('level'),level_name=ar.get('levelName'),
                 url=j.get('task',{}).get('url'),time=j.get('task',{}).get('time'),
                 final_url=j.get('page',{}).get('url'),status=j.get('page',{}).get('status'),
                 title=j.get('page',{}).get('title'),is_commerce=ar.get('isCommerce'),
                 checks={k:{z:v.get(z) for z in ['status','message','details']} for k,v in checks.items()})
        row['pass_count']=sum(v.get('status')=='pass' for k,v in checks.items() if k not in ['x402','mpp','ucp','acp','ap2']) if checks else None
        row['check_count']=sum(k not in ['x402','mpp','ucp','acp','ap2'] for k in checks)
        policies=(checks.get('robotsTxtAiRules',{}).get('details') or {}).get('botPolicies',[])
        row['bot_policies']={p['userAgent']:{k:p.get(k) for k in ['effectiveAccess','ruleSource']} for p in policies}
        cf.setdefault(key,[]).append(row)
    for records in [lh,cf]:
        for k in records:records[k].sort(key=lambda r:r['attempt'])
    return lh,cf


def summarize(lh,cf):
    l={k:v[0] for k,v in lh.items()}
    c={k:v[0] for k,v in cf.items()}
    matched=sorted(l.keys() & c.keys())
    measured={k:v for k,v in l.items() if v['outcome']=='measured'}
    audit_stats={}
    for k in sorted({a for v in measured.values() for a in v.get('audits',{})}):
        ct=Counter()
        for v in measured.values():
            a=v.get('audits',{}).get(k,{})
            mode=a.get('scoreDisplayMode')
            ct['missing' if not a else mode if mode in ['notApplicable','informative','manual','error'] else 'pass' if a.get('score')==1 else 'fail' if a.get('score')==0 else 'partial']+=1
        audit_stats[k]=dict(ct)
    checks={}
    for k in sorted({a for v in c.values() for a in v['checks']}):
        checks[k]=dict(Counter(v['checks'].get(k,{}).get('status','missing') for v in c.values()))
    bots={}
    for bot in sorted({a for v in c.values() for a in v['bot_policies']}):
        bots[bot]=dict(Counter(v['bot_policies'].get(bot,{}).get('effectiveAccess','missing') for v in c.values()))
    tree=[v.get('audits',{}).get('agent-accessibility-tree',{}).get('score') for v in measured.values()]
    names=['chatgpt-user','claude-user','perplexity-user']
    training=['gptbot','claudebot','google-extended','ccbot']
    search=['oai-searchbot','claude-searchbot','perplexitybot']
    grouped={}
    for group,botnames in [('user_fetchers',names),('training_subset',training),('ai_search',search)]:
        grouped[group]=dict(Counter('disallowed' if any(v['bot_policies'].get(b,{}).get('effectiveAccess')=='disallowed' for b in botnames) else 'allowed' if all(v['bot_policies'].get(b,{}).get('effectiveAccess')=='allowed' for b in botnames) else 'unknown' for v in c.values()))
    return dict(lighthouse_sites=len(l),cloudflare_sites=len(c),matched=len(matched),
        lighthouse_attempts=dict(Counter(len(v) for v in lh.values())), cloudflare_attempts=dict(Counter(len(v) for v in cf.values())),
        lh_outcomes=dict(Counter(v['outcome'] for v in l.values())),
        lh_status=dict(Counter(str(v['status']) for v in l.values())),
        cf_status=dict(Counter(str(v['status']) for v in c.values())),
        lh_requested_nonroot=sum(urlparse(v['requested_url'] or '').path not in ['', '/'] for v in l.values()),
        lh_final_nonroot=sum(urlparse(v['final_url'] or '').path not in ['', '/'] for v in l.values()),
        lh_edge_blocked=sum(bool(v['edge_blocked']) for v in l.values()),
        cf_levels=dict(Counter(str(v['level'])+': '+str(v['level_name']) for v in c.values())),
        lh_agentic_all=describe(v['agentic'] for v in l.values()),
        lh_agentic_measured=describe(v['agentic'] for v in measured.values()),
        lh_accessibility_measured=describe(v['accessibility'] for v in measured.values()),
        lh_tree_score=describe(tree), cf_pass_count=describe(v['pass_count'] for v in c.values()),
        agentic_accessibility=correlation([v['agentic'] for v in measured.values()],[v['accessibility'] for v in measured.values()]),
        agentic_cls=correlation([v['agentic'] for v in measured.values()],[v['cls'] for v in measured.values()]),
        cf_lh_pass_correlation=correlation([c[k]['pass_count'] for k in matched if k in measured],[l[k]['agentic'] for k in matched if k in measured]),
        cf_lh_level_correlation=correlation([c[k]['level'] for k in matched if k in measured],[l[k]['agentic'] for k in matched if k in measured]),
        cf_check_status=checks,bot_access=bots,bot_groups=grouped,lh_audits=audit_stats,
        agentic_weights=dict(Counter(json.dumps(v.get('agentic_weights'),sort_keys=True) for v in l.values())),
        versions=dict(Counter((v.get('versions') or {}).get('lighthouse','missing') for v in l.values())))


waves={w.name:extract_wave(w.name) for w in sorted(ROOT.iterdir()) if w.is_dir()}
summary={k:summarize(*v) for k,v in waves.items()}
base_l,base_c=waves['T0-2026-11-18']
repeat_l,repeat_c=waves['T0-2026-11-18r']
summary['reliability']={
    'lh_first':compare({k:v[0] for k,v in base_l.items()},{k:v[0] for k,v in repeat_l.items()},'agentic'),
    'lh_last':compare({k:v[-1] for k,v in base_l.items()},{k:v[-1] for k,v in repeat_l.items()},'agentic'),
    'cf_level':compare({k:v[0] for k,v in base_c.items()},{k:v[0] for k,v in repeat_c.items()},'level'),
    'cf_pass_count':compare({k:v[0] for k,v in base_c.items()},{k:v[0] for k,v in repeat_c.items()},'pass_count')}
summary['rechecks']={'lh_first_to_last':compare({k:v[0] for k,v in base_l.items() if len(v)>1},{k:v[-1] for k,v in base_l.items() if len(v)>1},'agentic'),
    'cf_first_to_last':compare({k:v[0] for k,v in base_c.items() if len(v)>1},{k:v[-1] for k,v in base_c.items() if len(v)>1},'pass_count')}
(OUT/'summary.json').write_text(json.dumps(summary,indent=2))
(OUT/'selected_fields.json').write_text(json.dumps({w:{'lighthouse':l,'cloudflare':c} for w,(l,c) in waves.items()},indent=2))
for w,s in summary.items():
    print('\n'+w)
    if 'lh_audits' in s:
        print(json.dumps({k:v for k,v in s.items() if k not in ['lh_audits','cf_check_status','bot_access','agentic_weights']},indent=2))
        print('CF CHECKS',json.dumps(s['cf_check_status']))
        print('LH KEY AUDITS',json.dumps({k:v for k,v in s['lh_audits'].items() if k in ['agent-accessibility-tree','cumulative-layout-shift','webmcp-form-coverage','webmcp-registered-tools','llms-txt','ard-schema']}))
    else:print(json.dumps(s,indent=2))

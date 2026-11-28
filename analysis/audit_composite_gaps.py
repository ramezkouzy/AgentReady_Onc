"""Read-only diagnosis of composite missingness and archived recovery candidates.

Writes a separate audit; does not alter scores, selection rules or request sites.
"""
import gzip, hashlib, json, math
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit
import pandas as pd
from composite_measures import WEIGHTS,RETRIEVAL,origin,document_key,policy,tri_and,tri_or,check_value

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'outputs/analysis_2026_11_28';OUT=ROOT/'outputs/composite_gap_audit_2026_11_28';OUT.mkdir(exist_ok=True)
RAW=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw')
d=pd.read_csv(BASE/'composite_url_scores.csv');p=pd.read_csv(ROOT/'expanded_audit/runs/pages_full_v2/page_metrics.csv')
v=pd.read_csv(ROOT/'outputs/page_vendor_results/page_vendor_metrics.csv')
keys=list(WEIGHTS);missing=d[keys].isna();counts=missing.sum(axis=1)
trace=d[['page_id','listed_url','effective_origin']].copy()
trace['missing_component_count']=counts
trace['missing_components']=['; '.join(missing.columns[r]) for r in missing.to_numpy()]
reason_counts=defaultdict(Counter)
by_page={};by_origin={};latest_llms={};latest_robots={};loaded=0
def load(f):
    b=f.read_bytes();return json.loads(gzip.decompress(b) if f.suffix=='.gz' else b)
def note(index,key,value,time,file):
    priority=(time or '',str(file))
    if key not in index or priority>index[key][0]:index[key]=(priority,value,str(file))
def flatten(raw):
    ar=((raw.get('meta') or {}).get('processors') or {}).get('agentReadiness') or {}
    return {k:x for group in (ar.get('checks') or {}).values() for k,x in group.items()}
paths={Path(x) for x in v['cloudflare.raw_result_file'].dropna()}
paths.update(RAW.glob('*/cloudflare/*.json'))
roots=pd.read_csv(BASE/'composite_origin_features.csv')
paths.update(Path(x) for x in roots.source_file.dropna())
for f in sorted(paths):
    if not f.is_file():continue
    raw=load(f)
    if not isinstance(raw,dict):continue
    checks=flatten(raw);time=(raw.get('task') or {}).get('time') or ''
    loaded+=1
    task=raw.get('task') or {};page=raw.get('page') or {}
    try:good=task.get('success') is True and 200<=int(page.get('status',0))<300
    except (TypeError,ValueError):good=False
    for name in ['sitemap','contentSignals','mcpServerCard','apiCatalog','oauthDiscovery','oauthProtectedResource']:
        c=checks.get(name)
        if not c:continue
        os={origin((e.get('request') or {}).get('url')) for e in c.get('evidence',[]) if e.get('action')=='fetch'}-{None}
        for o in os:note(by_origin,(name,o),check_value(c,o),time,f)
    rc=checks.get('robotsTxt') or checks.get('robotsTxtAiRules') or {}
    for e in rc.get('evidence',[]):
        u=(e.get('request') or {}).get('url','');o=origin(u)
        if e.get('action')!='fetch' or not o or urlsplit(u).path!='/robots.txt':continue
        status=(e.get('response') or {}).get('status');rules=None;present=None
        if status in [404,410]:rules={};present=0.
        elif status==200:
            proc=(((raw.get('meta') or {}).get('processors') or {}).get('robotsTxt') or {}).get('data') or []
            if len(proc)==1 and isinstance(proc[0].get('rules'),dict):rules=proc[0]['rules'];present=1.
        note(latest_robots,o,(present,rules),time,f)
    for name in ['linkHeaders','markdownNegotiation']:
        c=checks.get(name)
        if not c:continue
        fetch_keys={document_key((e.get('request') or {}).get('url')) for e in c.get('evidence',[]) if e.get('action')=='fetch'}-{None}
        if len(fetch_keys)==1:
            key=next(iter(fetch_keys));value=check_value(c,successful_page=good)
            # A check with actual 2xx evidence can be used even if its parent scan failed.
            if c.get('status')=='pass' and any(200<=int((e.get('response') or {}).get('status') or 0)<300 for e in c.get('evidence',[]) if e.get('action')=='fetch'):value=1.
            note(by_page,(name,key),value,time,f)
        elif not fetch_keys and good:
            note(by_page,(name,document_key(page.get('url'))),check_value(c,successful_page=True),time,f)
for f in sorted(RAW.glob('* /lighthouse/*.worker.json')):pass # no glob expansion into unrelated project folders
for f in sorted(RAW.glob('*/lighthouse/*.worker.json')):
    raw=load(f);fc=(raw.get('fetch_checks') or {}).get('llms_txt') or {};o=origin(fc.get('url'))
    if not o:continue
    status=fc.get('status');length=fc.get('content_length');value=None
    if status in [404,410,204]:value=0.
    elif status==200:
        if fc.get('body_kind')=='html' or fc.get('reason')=='soft_404':value=0.
        elif isinstance(length,(int,float)) and fc.get('body_kind')=='text':value=float(length>0 and math.ceil(length/4)<=32768)
    note(latest_llms,o,value,raw.get('started_utc') or '',f)

pm=p.set_index('page_id');vm=v.set_index('page_id');candidate=d[keys].copy();recoveries=[]
for i,row in d.iterrows():
    technical=pm.loc[row.page_id];vendor=vm.loc[row.page_id];o=row.effective_origin if isinstance(row.effective_origin,str) else None
    page_url=technical.get('page.http.url')
    if not isinstance(page_url,str):page_url=technical.get('page.browser.url')
    if not isinstance(page_url,str):page_url=row.listed_url
    for component in keys:
        if pd.notna(row[component]):continue
        value=None;source=None
        if component in ['link_header','markdown']:
            name={'link_header':'linkHeaders','markdown':'markdownNegotiation'}[component]
            entry=by_page.get((name,document_key(page_url)))
            if entry:value,source=entry[1],entry[2]
            if vendor['cloudflare.state']!='measured':reason='parent Cloudflare report unusable; individual saved check may still be informative'
            elif not bool(row.vendor_page_alignment):reason='Cloudflare and technical final documents do not align'
            else:reason='check fetch inconclusive or requests a different document'
        elif component in ['robots_present','retrieval_allowed']:
            entry=latest_robots.get(o)
            if entry:
                present,rules=entry[1];source=entry[2]
                if component=='robots_present':value=present
                elif rules is not None:
                    u=urlsplit(page_url);path=(u.path or '/')+('?' + u.query if u.query else '')
                    value=tri_and([float(policy(rules,b,path)[0]) for b in RETRIEVAL])
            reason='retained origin robots response/rules unavailable or unaligned'
        elif component in ['sitemap','content_signal']:
            entry=by_origin.get(({'sitemap':'sitemap','content_signal':'contentSignals'}[component],o))
            if entry:value,source=entry[1],entry[2]
            reason='retained origin resource check incomplete, denied, timed out or unaligned'
        elif component=='llms_within_ceiling':
            entry=latest_llms.get(o)
            if entry:value,source=entry[1],entry[2]
            rr=roots[roots.effective_origin.eq(o)]
            reason=str(rr.iloc[0].llms_evidence) if len(rr) else 'no matching origin evidence'
        elif component=='protocol':
            entries=[by_origin.get((k,o)) for k in ['mcpServerCard','apiCatalog','oauthDiscovery','oauthProtectedResource']]
            value=tri_or([e[1] if e else None for e in entries]+[None if pd.isna(row.webmcp_toolname) else row.webmcp_toolname])
            source='; '.join(sorted({e[2] for e in entries if e}))
            reason='at least one protocol option unresolved; no positively detected option'
        elif component=='access_http':reason='invalid target' if technical['page.http.state']=='invalid_url' else 'no usable standalone HTTP response'
        elif component=='html_efficiency':reason='standalone HTTP HTML not measurable: '+str(technical['page.http.state'])
        elif component=='ssr_ratio':
            if technical['page.http.state']!='measured':reason='standalone HTTP HTML not measurable: '+str(technical['page.http.state'])
            elif technical['page.browser.state']!='measured':reason='browser not measurable: '+str(technical['page.browser.state'])
            elif pd.notna(technical['page.rendered_main_tokens']) and technical['page.rendered_main_tokens']<50:reason='suppressed by >=50 rendered-token quality screen'
            else:reason='standalone HTTP and browser final documents differ'
        else:reason='browser-derived feature not measurable: '+str(technical['page.browser.state'])
        reason_counts[component][reason]+=1
        if value is not None:
            candidate.loc[i,component]=value
            recoveries.append(dict(page_id=row.page_id,listed_url=row.listed_url,component=component,candidate_value=value,
                                   archived_source=source,selection='latest archived matching-resource attempt, including unsuccessful attempts; candidates only'))
    if row.effective_origin and isinstance(row.effective_origin,str):
        trace.loc[i,'missing_origin_components']='; '.join(k for k in ['robots_present','retrieval_allowed','content_signal','sitemap','llms_within_ceiling','protocol'] if pd.isna(row[k]))

trace.to_csv(OUT/'missing_components_by_url.csv',index=False)
pd.DataFrame(recoveries).to_csv(OUT/'archived_recovery_candidates.csv',index=False)
recovery_counts=Counter(r['component'] for r in recoveries)
summary=[]
for k in keys:
    relevant=d[d[k].isna()];roots_needed=relevant.effective_origin.dropna().nunique()
    summary.append(dict(component=k,missing_urls=int(missing[k].sum()),latest_archive_candidate_urls=recovery_counts[k],
                        distinct_observed_origins_with_missing_component=roots_needed))
pd.DataFrame(summary).to_csv(OUT/'missing_component_summary.csv',index=False)
reason_rows=[dict(component=k,reason=reason,urls=n) for k,c in reason_counts.items() for reason,n in c.items()]
pd.DataFrame(reason_rows).to_csv(OUT/'missing_reasons.csv',index=False)
single=missing.loc[counts.eq(1)].sum()
core=['access_http','ssr_ratio','healthcare_jsonld','semantic_controls','canonical','temporal','html_efficiency']
out=dict(total_urls=len(d),complete_urls=int(counts.eq(0).sum()),incomplete_urls=int(counts.gt(0).sum()),
         missing_component_count_distribution=counts.value_counts().sort_index().to_dict(),
         single_missing_component=single[single.gt(0)].to_dict(),
         incomplete_but_all_core_page_measurements_present=int((~missing[core].any(axis=1)&missing.any(axis=1)).sum()),
         missingness_reasons={k:dict(v) for k,v in reason_counts.items()},
         latest_archived_resource_candidate_counts=dict(recovery_counts),
         potentially_complete_after_archived_supplements=int(candidate.notna().all(axis=1).sum()),
         newly_complete_archive_candidates=int((candidate.notna().all(axis=1)&counts.gt(0)).sum()),
         cloudflare_archives_inspected=loaded,
         qualification='Diagnostic candidates, not applied to published results. Supplemental source/time selection needs explicit documentation; endpoint definitions and current known results are not changed.',
         website_requests=0,published_analysis_changed=False)
(OUT/'gap_audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))

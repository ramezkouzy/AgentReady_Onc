"""Recover only unresolved composite cells, with deterministic archive selection."""
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import pandas as pd
from composite_measures import WEIGHTS, RETRIEVAL, TRAINING, origin, document_key, policy, tri_and, tri_or
from recovery_resources import provider_value, PROTOCOL_PATHS, SITEMAP_PATHS, LINK_RELS
from recovery_html import measure_site

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'outputs/analysis_2026_11_28'
OUT = ROOT/'outputs/composite_recovery_2026_11_28'
OUT.mkdir(exist_ok=True)
RAW = Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw')
PAGE = ROOT/'expanded_audit/runs/pages_full_v2'
features = pd.read_csv(BASE/'composite_measurements.csv')
page = pd.read_csv(PAGE/'page_metrics.csv').set_index('page_id')
vendors = pd.read_csv(ROOT/'outputs/page_vendor_results/page_vendor_metrics.csv').set_index('page_id')
baseline = features.copy(deep=True)
files = {}; cache = {}; root_index = {}; page_index = {}; robot_index = {}; llms_index = {}
endpoint_index = {}
sitemap_discovery = {}
ledger = []; protocols = {}; policies = []; core_sources = {}; aux_sources = {}

def load(p):
    p = Path(p); b = p.read_bytes(); files[str(p)] = hashlib.sha256(b).hexdigest()
    return json.loads(gzip.decompress(b) if p.suffix == '.gz' else b)

def clean(x):
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,list): return [clean(v) for v in x]
    if isinstance(x,float) and not math.isfinite(x): return None
    return x

def dump(name, x): (OUT/name).write_text(json.dumps(clean(x),indent=2,allow_nan=False)+'\n')

def note(index, key, value, time, file, reason, detail=None):
    priority = (time or '', str(file))
    if key not in index or priority > index[key]['priority']:
        index[key] = dict(priority=priority, value=value, observed_utc=time, source=str(file),
                          reason=reason, detail=detail)

def flatten(raw):
    ar = (raw.get('meta') or {}).get('processors',{}).get('agentReadiness') or {}
    return {k:c for group in (ar.get('checks') or {}).values() for k,c in group.items()}

def re_denied(check):
    return check.get('status')=='fail' and bool(re.search(r'status\s+(?:401|403|429|5\d\d)\b',check.get('message') or '',re.I))

cf_paths = {Path(x) for x in vendors['cloudflare.raw_result_file'].dropna()}
cf_paths.update(RAW.glob('*/cloudflare/*.json'))
roots = pd.read_csv(BASE/'composite_origin_features.csv')
cf_paths.update(Path(x) for x in roots.source_file.dropna())
for p in sorted(cf_paths):
    raw = load(p); cache[str(p)] = raw
    c = flatten(raw); task=raw.get('task') or {}; main=raw.get('page') or {}; time=task.get('time')
    try: good=task.get('success') is True and 200 <= int(main.get('status',0)) < 300
    except (TypeError,ValueError): good=False
    kindpaths={suffix:kind for kind,paths in PROTOCOL_PATHS.items() for suffix in paths}
    kindpaths.update({suffix:'sitemap' for suffix in SITEMAP_PATHS})
    for check in c.values():
        for event in check.get('evidence',[]):
            if event.get('action')!='fetch':continue
            url=(event.get('request') or {}).get('url','');key=document_key(url)
            kind=kindpaths.get(urlsplit(url).path);response=event.get('response') or {};status=response.get('status')
            if not key or not kind:continue
            value=None;reason='unresolved_archived_endpoint'
            if status in {404,410}:value=0.;reason='archived_endpoint_404_410'
            elif isinstance(status,int) and 200<=status<300:
                finding=(event.get('finding') or {}).get('outcome')
                if check.get('status')=='fail' and finding=='negative':value=0.;reason='provider_endpoint_negative_with_2xx'
                elif check.get('status')=='pass' and finding=='positive':value=1.;reason='provider_endpoint_positive_with_2xx'
            note(endpoint_index,kind+'\0'+key,value,time,p,reason,{'status':status,'requested_url':url,'kind':kind})
    for name in ['sitemap','contentSignals','mcpServerCard','apiCatalog','oauthDiscovery','oauthProtectedResource']:
        check=c.get(name)
        if not check: continue
        origins={origin((e.get('request') or {}).get('url')) for e in check.get('evidence',[]) if e.get('action')=='fetch'}-{None}
        for o in origins:
            value,reason=provider_value(check,expected_origin=o)
            note(root_index,(o,name),value,time,p,reason)
    for name in ['robotsTxt','robotsTxtAiRules']:
        check=c.get(name) or {}
        for e in check.get('evidence',[]):
            u=(e.get('request') or {}).get('url','');o=origin(u);res=e.get('response') or {}
            if e.get('action')!='fetch' or not o or urlsplit(u).path!='/robots.txt': continue
            s=res.get('status');value=rules=None;data=[]
            if s in {404,410}: value=0.;rules={}
            elif s==200:
                data=(raw.get('meta') or {}).get('processors',{}).get('robotsTxt',{}).get('data') or []
                if len(data)==1 and isinstance(data[0].get('rules'),dict):
                    value=1.;rules=data[0]['rules']
            note(robot_index,o,value,time,p,'full_processor_rules' if value==1 else 'robots_404_410' if value==0 else 'robots_unresolved',rules)
            if value==1 and data:
                declared=[u for u in (data[0].get('sitemaps') or []) if isinstance(u,str) and origin(u)]
                note(sitemap_discovery,o,None,time,p,'latest_complete_robots_for_candidate_discovery_only',declared)
    for name in ['linkHeaders','markdownNegotiation']:
        check=c.get(name)
        if not check: continue
        fetch_keys={document_key((e.get('request') or {}).get('url')) for e in check.get('evidence',[]) if e.get('action')=='fetch'}-{None}
        # No matching-document inference from an origin check or a different page.
        keys=fetch_keys or ({document_key(main.get('url'))} if good else set())
        for key in keys-{None}:
            value,reason=provider_value(check,page_document=key,successful_page=good and key==document_key(main.get('url')))
            note(page_index,(key,name),value,time,p,reason)

for p in sorted(RAW.glob('*/lighthouse/*.worker.json')):
    raw=load(p);fc=(raw.get('fetch_checks') or {}).get('llms_txt') or {};o=origin(fc.get('url'))
    if not o: continue
    s=fc.get('status');n=fc.get('content_length');value=tokens=None
    if s in {404,410,204}: value=0.
    elif s==200:
        if fc.get('body_kind')=='html' or fc.get('reason')=='soft_404': value=0.
        elif isinstance(n,(float,int)) and fc.get('body_kind')=='text':
            tokens=math.ceil(n/4);value=float(n>0 and tokens<=32768)
    note(llms_index,o,value,raw.get('started_utc'),p,'worker_status_resolved' if value is not None else 'worker_unresolved',{'estimated_tokens':tokens})

# Production technical archives only; pilot and superseded engineering runs excluded.
tech_index=defaultdict(list)
for run in ['full_v1','pages_full_v2']:
    directory=ROOT/'expanded_audit/runs'/run
    for p in sorted((directory/'sites').glob('*.json')):
        site=load(p);key=document_key(site.get('requested_url'))
        record=(site.get('finished_utc') or '',str(p),site,directory)
        if key: tech_index[key].append(record)
        for client in ['http','browser']:
            key=document_key((site.get(client) or {}).get('url'))
            if key:tech_index[key].append(record)

def use(i, component, item, stage='archive'):
    if item is None or item.get('value') is None or pd.notna(features.loc[i,component]): return
    features.loc[i,component]=item['value']
    ledger.append(dict(page_id=features.loc[i,'page_id'],component=component,
        baseline_value=None,value=item['value'],stage=stage,source=item['source'],
        observed_utc=item.get('observed_utc'),reason=item.get('reason'),
        detail_json=json.dumps(item.get('detail'),sort_keys=True)))

corrections=[]
for i,row in features.iterrows():
    pid=row.page_id; v=vendors.loc[pid];p=page.loc[pid]
    url=next((u for u in [p.get('page.http.url'),p.get('page.browser.url'),p.get('target_url')] if isinstance(u,str) and origin(u)),None)
    key=document_key(url)
    # Repair the demonstrated baseline misclassification of denied Markdown requests.
    file=v.get('cloudflare.raw_result_file');raw=cache.get(file)
    check=flatten(raw).get('markdownNegotiation',{}) if raw else {}
    if pd.notna(row.markdown) and re_denied(check):
        features.loc[i,'markdown']=float('nan')
        corrections.append(dict(page_id=pid,component='markdown',baseline_value=float(row.markdown),
            corrected_value=None,reason='legacy_summary_reports_denied_or_server_error_not_observed_absence',source=file))
    own_site_file=PAGE/'sites'/f'{pid}.json';own_site=load(own_site_file);own_browser=own_site.get('browser') or {}
    modified=(own_browser.get('headers') or {}).get('last-modified')
    try:
        if row.temporal==0 and own_browser.get('state')=='measured' and modified and parsedate_to_datetime(modified):
            features.loc[i,'temporal']=1.
            corrections.append(dict(page_id=pid,component='temporal',baseline_value=0.,corrected_value=1.,
                reason='measured_browser_Last_Modified_was_omitted_by_original_extractor',source=str(own_site_file)))
    except (ValueError,TypeError,OverflowError):pass
    # A latest alternative record is selected without filtering by measurement success.
    own=str(PAGE/'sites'/f'{pid}.json')
    if pd.isna(features.loc[i,'temporal']):
        current=load(own);http=current.get('http') or {};modified=(http.get('headers') or {}).get('last-modified')
        try:
            if http.get('state')=='measured' and modified and parsedate_to_datetime(modified):
                use(i,'temporal',dict(value=1.,source=own,observed_utc=current.get('finished_utc'),reason='positive_archived_last_modified_sufficient_for_temporal_OR'))
        except (ValueError,TypeError,OverflowError):pass
    choices={r[1]:r for r in tech_index.get(key,[]) if r[1]!=own}
    alternative=max(choices.values(),key=lambda r:r[:2]) if choices else None
    if alternative:
        time,file,site,directory=alternative
        values,extra=measure_site(site,directory,files)
        for component,value in values.items():
            if pd.isna(features.loc[i,component]):
                use(i,component,dict(value=value,source=file,observed_utc=time,reason='latest_matching_production_technical_archive'))
                core_sources[(pid,component)]=file
        for name,value in extra.items():
            if name=='any_schema_markup': name='recovered_any_schema_markup'
            if name not in features or pd.isna(features.loc[i,name]):
                features.loc[i,name]=value;aux_sources[(pid,name)]=file
        if pd.isna(features.loc[i,'effective_origin']):
            final=next((u for u in [(site.get('http') or {}).get('url'),(site.get('browser') or {}).get('url')] if origin(u)),None)
            if final: features.loc[i,'effective_origin']=origin(final);url=final;key=document_key(final)
    o=features.loc[i,'effective_origin'] if pd.notna(features.loc[i,'effective_origin']) else None
    for component,name in [('link_header','linkHeaders'),('markdown','markdownNegotiation')]:
        use(i,component,page_index.get((key,name)))
    for component,name in [('sitemap','sitemap'),('content_signal','contentSignals')]:
        use(i,component,root_index.get((o,name)))
    use(i,'llms_within_ceiling',llms_index.get(o))
    rob=robot_index.get(o)
    if rob:
        use(i,'robots_present',rob)
        if rob['detail'] is not None and url:
            u=urlsplit(url);path=(u.path or '/')+('?' + u.query if u.query else '')
            permissions={b:float(policy(rob['detail'],b,path)[0]) for b in RETRIEVAL+TRAINING+['chatgpt-user','perplexity-user']}
            item={**rob,'value':tri_and([permissions[b] for b in RETRIEVAL]),'detail':permissions}
            use(i,'retrieval_allowed',item)
            policies.append(dict(page_id=pid,origin=o,path=path,permissions=permissions,source=rob['source'],observed_utc=rob['observed_utc']))
            if rob['value']==0:use(i,'content_signal',{**rob,'value':0.})
    entries=[root_index.get((o,k)) for k in ['mcpServerCard','apiCatalog','oauthDiscovery','oauthProtectedResource']]
    protocol_values=[e['value'] if e else None for e in entries]
    web=features.loc[i,'webmcp_toolname'] if 'webmcp_toolname' in features else None
    web=None if pd.isna(web) else float(web)
    value=tri_or(protocol_values+[web]);protocols[pid]={k:e for k,e in zip(['mcp','api_catalog','oauth','protected_resource'],entries)}
    if value is not None:
        use(i,'protocol',dict(value=value,source='; '.join(sorted({e['source'] for e in entries if e})),
            observed_utc=max([e.get('observed_utc') or '' for e in entries if e],default=None),reason='tri_state_protocol_union',detail=protocol_values+[web]))

features.to_csv(OUT/'archive_measurements.csv',index=False)
pd.DataFrame(ledger).to_csv(OUT/'archive_recovery_ledger.csv',index=False)
pd.DataFrame(corrections).to_csv(OUT/'baseline_corrections.csv',index=False)
dump('archive_protocol_components.json',protocols);dump('archive_recovered_policies.json',policies)
dump('archive_resource_index.json',{'roots':[{'origin':k[0],'check':k[1],**v} for k,v in root_index.items()],
    'robots':robot_index,'llms':llms_index})
dump('archive_endpoint_evidence.json',endpoint_index)
dump('archive_sitemap_discovery.json',sitemap_discovery)
dump('archive_evidence_manifest.json',{'files':files,'selection':'latest matching production archive attempt, including unsuccessful attempts; never select latest success',
    'excluded':'pilot and superseded engineering technical runs','website_requests':0})
summary={'baseline_complete':int(baseline[list(WEIGHTS)].notna().all(axis=1).sum()),
    'baseline_corrections':len(corrections),'recovered_cells':len(ledger),'recovered_by_component':dict(Counter(x['component'] for x in ledger)),
    'archive_complete':int(features[list(WEIGHTS)].notna().all(axis=1).sum()),
    'remaining_missing':{k:int(features[k].isna().sum()) for k in WEIGHTS},'archived_files_hashed':len(files),'website_requests':0}
dump('archive_summary.json',summary);print(json.dumps(summary,indent=2))

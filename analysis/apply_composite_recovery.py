"""Assemble supplemental measurements and a cell-level, source-auditable ledger."""
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urljoin
import pandas as pd
from composite_measures import WEIGHTS, RETRIEVAL, TRAINING, origin, document_key, policy, tri_and, tri_or
from recovery_resources import resource_value, PROTOCOL_PATHS, SITEMAP_PATHS
from recovery_html import measure_site

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/composite_recovery_2026_11_28'
BASE=ROOT/'outputs/analysis_2026_11_28';PAGE=ROOT/'expanded_audit/runs/pages_full_v2'
d=pd.read_csv(OUT/'archive_measurements.csv');baseline=pd.read_csv(BASE/'composite_measurements.csv').set_index('page_id')
page=pd.read_csv(PAGE/'page_metrics.csv').set_index('page_id')
frame={x['page_id']:x for x in json.loads((ROOT/'expanded_audit/config/pages/frame.json').read_text())}
vendors=pd.read_csv(ROOT/'outputs/page_vendor_results/page_vendor_metrics.csv').set_index('page_id')
index=json.loads((OUT/'archive_resource_index.json').read_text());root_index={(x['origin'],x['check']):x for x in index['roots']}
endpoint_index=json.loads((OUT/'archive_endpoint_evidence.json').read_text())
sitemap_discovery=json.loads((OUT/'archive_sitemap_discovery.json').read_text())
archive_ledger=pd.read_csv(OUT/'archive_recovery_ledger.csv').to_dict('records');ledger=list(archive_ledger)
corrections=pd.read_csv(OUT/'baseline_corrections.csv').to_dict('records')
cell_source={(x['page_id'],x['component']):x for x in ledger};files={};cache={};attempts=[]
policy_rows={};protocol_rows={};request_jobs={};resource_results={};page_attempts={}
dns_failures={};transport_deferred=[]
original_bots=pd.read_csv(BASE/'composite_bot_policies.csv')
for pid,g in original_bots.groupby('page_id'):
 policy_rows[pid]={'permissions':{r.bot:float(r.permitted) for _,r in g.iterrows()},'source':'baseline_bot_policy_table'}
for x in json.loads((OUT/'archive_recovered_policies.json').read_text()):
 if (x['page_id'],'retrieval_allowed') in cell_source:policy_rows[x['page_id']]=x

def tidy(x):
 if isinstance(x,dict):return {k:tidy(v) for k,v in x.items()}
 if isinstance(x,list):return [tidy(v) for v in x]
 if isinstance(x,float) and not math.isfinite(x):return None
 return x
def dump(n,x):(OUT/n).write_text(json.dumps(tidy(x),indent=2,allow_nan=False)+'\n')
def load(p):
 p=Path(p)
 if str(p) not in cache:
  raw=p.read_bytes();files[str(p)]=hashlib.sha256(raw).hexdigest();cache[str(p)]=json.loads(gzip.decompress(raw) if p.suffix=='.gz' else raw)
 return cache[str(p)]
def read_body(ref,directory):
 p=Path(directory)/ref['path'];raw=p.read_bytes();files[str(p)]=hashlib.sha256(raw).hexdigest();b=gzip.decompress(raw)
 assert hashlib.sha256(b).hexdigest()==ref['sha256'];return b
def absolute_client(client,directory):
 client=dict(client)
 for k,v in list(client.items()):
  if isinstance(v,dict) and 'path' in v and 'sha256' in v:client[k]={**v,'path':str(Path(directory)/v['path'])}
 return client
def add(i,k,value,source,stage,reason,time=None,detail=None):
 if value is None or pd.notna(d.loc[i,k]):return False
 d.loc[i,k]=float(value)
 x={'page_id':d.loc[i,'page_id'],'component':k,'baseline_value':baseline.loc[d.loc[i,'page_id'],k],
    'value':float(value),'stage':stage,'source':source,'observed_utc':time,'reason':reason,'detail_json':json.dumps(tidy(detail),sort_keys=True)}
 ledger.append(x);cell_source[(x['page_id'],k)]=x;return True
def known_url(row):
 for u in [row.get('page.http.url'),row.get('page.browser.url')]:
  if isinstance(u,str) and origin(u):return u
 return None

# Load finished page jobs; applying a partial run is diagnostic only, not finalization.
for file in sorted((OUT/'page_checks/sites').glob('*.json')):
 rec=load(file)
 for pid in rec['page_ids']:page_attempts[pid]=(rec,file)
 error=(rec.get('http') or {}).get('error') or ''
 match=re.search(r'getaddrinfo ENOTFOUND\s+([^\s]+)',error)
 if match and match[1].rstrip('.').lower()==urlsplit(rec['url']).hostname:
  dns_failures[urlsplit(rec['url']).hostname]={'source':str(file),'reason':'requested_hostname_DNS_ENOTFOUND','observed_utc':rec.get('finished_utc')}
for directory in sorted(OUT.glob('resource_checks*'))+sorted(OUT.glob('resource_retry_checks*')):
 if not directory.is_dir():continue
 for file in sorted((directory/'sites').glob('*.json')):
  rec=load(file);res=rec.get('response') or {};body=read_body(res['body_archive'],directory) if res.get('body_archive') else b''
  value,reason,detail=resource_value(rec['kind'],res.get('status'),res.get('headers') or {},body,rec['url'],res.get('url') or rec['url'],res.get('truncated',False))
  item={'value':value,'reason':reason,'detail':detail,'source':str(file),'observed_utc':rec.get('finished_utc'),
        'response':res,'requested_url':rec['url'],'kind':rec['kind']}
  resource_results[(rec['kind'],document_key(rec['url']))]=item
  attempts.append({'job_id':rec['job_id'],'kind':rec['kind'],'requested_url':rec['url'],'status':res.get('status'),
      'reason':reason,'error':(res.get('error') or '').split('\n')[0],'value':value,'detail_json':json.dumps(tidy(detail),sort_keys=True),'source':str(file),'observed_utc':rec.get('finished_utc')})

for i,row in d.iterrows():
 pid=row.page_id;p=page.loc[pid];base_site_file=PAGE/'sites'/f'{pid}.json';base_site=load(base_site_file)
 anchor=known_url(p) or frame[pid]['target_url']
 had_response=bool((base_site.get('http') or {}).get('status') is not None or (base_site.get('browser') or {}).get('status') is not None)
 d.loc[i,'recovery_destination_changed']=False;d.loc[i,'recovery_access_conflict']=False
 if not frame[pid]['url_eligible']:
  d.loc[i,'recovery_origin_basis']='invalid_or_nonweb_target'
  d.loc[i,'recovery_resource_origin']=None
  d.loc[i,'recovery_document_url']=None
  continue
 if pid in page_attempts:
  rec,file=page_attempts[pid];directory=file.parent.parent
  newh=rec.get('http') or {};newb=rec.get('browser') or {}
  seen=next((x.get('url') for x in [newh,newb] if x.get('status') is not None and origin(x.get('url'))),None)
  # First successful transport can resolve an unknown final origin; changed known
  # destinations do not silently inherit measurements from a different document.
  changed=bool(had_response and seen and document_key(seen)!=document_key(anchor))
  d.loc[i,'recovery_destination_changed']=changed
  d.loc[i,'recovery_page_record']=str(file)
  d.loc[i,'recovery_http_status']=newh.get('status')
  d.loc[i,'recovery_http_state']=newh.get('state')
  d.loc[i,'recovery_browser_state']=newb.get('state')
  if newh.get('status') is not None and pd.notna(baseline.loc[pid,'access_http']) and (newh['status']!=200 or newh.get('state') in ['measured','non_html','challenge_signature']):
   observed=float(newh['status']==200 and newh.get('state') not in ['challenge_signature','extraction_error'])
   d.loc[i,'recovery_access_conflict']=observed!=baseline.loc[pid,'access_http']
  for component in [k for k in WEIGHTS if pd.isna(row[k])]:
   attempts.append({'page_id':pid,'kind':'page','component':component,'requested_url':rec['url'],
       'status':newh.get('status'),'browser_state':newb.get('state'),'reason':'destination_changed' if changed else 'targeted_page_attempt',
       'source':str(file),'observed_utc':rec.get('finished_utc')})
  if not changed:
   selected={};source_clients={}
   for client,comp in [('http','html_efficiency'),('browser','healthcare_jsonld')]:
    source=cell_source.get((pid,comp),{}).get('source')
    previous_file=Path(source) if isinstance(source,str) and source.endswith('.json') and Path(source).is_file() else base_site_file
    previous=load(previous_file);previous_dir=previous_file.parent.parent
    selected[client]=absolute_client(previous.get(client) or {},previous_dir);source_clients[client]=str(previous_file)
    fresh=newh if client=='http' else newb
    needs=any(pd.isna(d.loc[i,k]) for k in (['access_http','html_efficiency','ssr_ratio'] if client=='http' else ['healthcare_jsonld','semantic_controls','canonical','temporal','ssr_ratio']))
    if fresh.get('state')=='measured' and needs:
     selected[client]=absolute_client(fresh,directory);source_clients[client]=str(file)
   vals,extra=measure_site(selected,Path('/'),files)
   if newh.get('status') is not None and 'access_http' not in vals and (newh['status']!=200 or newh.get('state') in ['measured','non_html','challenge_signature']):
    vals['access_http']=float(newh['status']==200 and newh.get('state') not in ['challenge_signature','extraction_error'])
   for k,value in vals.items():
    add(i,k,value,str(file),'targeted_page','archived_body_reextraction',rec.get('finished_utc'),{'source_clients':source_clients})
   for k,value in extra.items():
    if k=='any_schema_markup':k='recovered_any_schema_markup'
    if k not in d or pd.isna(d.loc[i,k]):d.loc[i,k]=value
   if seen:
    anchor=seen
    if pd.isna(d.loc[i,'effective_origin']):d.loc[i,'effective_origin']=origin(seen)
   if newh.get('status') is not None:
    value,reason,detail=resource_value('link',newh.get('status'),newh.get('headers') or {},b'',rec['url'],newh.get('url') or rec['url'])
    if newh.get('state')=='challenge_signature':value=None;reason='challenge_response'
    add(i,'link_header',value,str(file),'targeted_page',reason,rec.get('finished_utc'),detail)
    if pd.isna(d.loc[i,'edge_signal']):
     server=(newh.get('headers') or {}).get('server','').lower()
     d.loc[i,'edge_signal']=next((x for x in ['cloudflare','akamai','imperva','cloudfront','fastly'] if x in server),'not_detected')
 # Resolve newly available origin context before planning any resource requests.
 o=d.loc[i,'effective_origin'] if pd.notna(d.loc[i,'effective_origin']) else origin(anchor)
 d.loc[i,'recovery_resource_origin']=o
 d.loc[i,'recovery_origin_basis']='observed_final' if pd.notna(d.loc[i,'effective_origin']) else 'requested_unresolved'
 d.loc[i,'recovery_document_url']=anchor
 for comp,name in [('content_signal','contentSignals'),('sitemap','sitemap')]:
  item=root_index.get((o,name))
  if item:add(i,comp,item['value'],item['source'],'archive_after_origin_resolution',item['reason'],item.get('observed_utc'))
 ll=index['llms'].get(o)
 if ll:
  used=add(i,'llms_within_ceiling',ll['value'],ll['source'],'archive_after_origin_resolution',ll['reason'],ll.get('observed_utc'))
  if used and ll.get('detail'):d.loc[i,'llms_estimated_tokens']=ll['detail'].get('estimated_tokens')
 robot=index['robots'].get(o)
 direct_robot=resource_results.get(('robots',document_key((o or '')+'/robots.txt')))
 if direct_robot and direct_robot['value'] is not None:
  robot={**direct_robot,'detail':direct_robot['detail'].get('rules') if direct_robot['value']==1 else {},'stage':'targeted_resource'}
  signal=float(bool(direct_robot['detail'].get('content_signals'))) if direct_robot['value']==1 else 0.
  add(i,'content_signal',signal,robot['source'],'targeted_resource',robot['reason'],robot.get('observed_utc'))
 if robot:
  add(i,'robots_present',robot['value'],robot['source'],robot.get('stage','archive_after_origin_resolution'),robot['reason'],robot.get('observed_utc'))
  if robot['detail'] is not None and anchor:
   u=urlsplit(anchor);path=(u.path or '/')+('?' + u.query if u.query else '')
   permissions={b:float(policy(robot['detail'],b,path)[0]) for b in RETRIEVAL+TRAINING+['chatgpt-user','perplexity-user']}
   used=add(i,'retrieval_allowed',tri_and([permissions[b] for b in RETRIEVAL]),robot['source'],robot.get('stage','archive_after_origin_resolution'),'exact_path_robots_policy',robot.get('observed_utc'),permissions)
   if used:policy_rows[pid]={'permissions':permissions,'source':robot['source'],'observed_utc':robot.get('observed_utc'),'path':path,'origin':o}
   if robot['value']==0:add(i,'content_signal',0.,robot['source'],robot.get('stage','archive_after_origin_resolution'),'robots_absent_no_content_signal',robot.get('observed_utc'))
 # Actual resource attempts, each cached by kind, full URL and Accept representation.
 def result(kind,url):
  direct=resource_results.get((kind,document_key(url)))
  if direct:return direct
  archived=endpoint_index.get(kind+'\0'+str(document_key(url)))
  if archived and archived.get('value') is not None:return {**archived,'detail':{},'response':{'url':url},'stage':'archived_endpoint'}
  return None
 def request(kind,url,headers=None):
  if not origin(url):return
  if urlsplit(url).hostname in dns_failures:
   transport_deferred.append({'page_id':pid,'kind':kind,'url':url,**dns_failures[urlsplit(url).hostname]})
   return
  key=(kind,document_key(url));job_id=kind+'-'+hashlib.sha256((kind+'\0'+document_key(url)).encode()).hexdigest()[:20]
  job=request_jobs.setdefault(key,{'job_id':job_id,'kind':kind,'url':url,'headers':headers or {},'page_ids':[],'rate_keys':[]})
  if pid not in job['page_ids']:job['page_ids'].append(pid)
  job['rate_keys']=sorted(set(job['rate_keys']+frame[pid].get('domain_site_ids',[])+[o]))
 for comp,kind,url,headers in [('markdown','markdown',anchor,{'Accept':'text/markdown'}),('llms_within_ceiling','llms',(o or '')+'/llms.txt',{'Accept':'text/plain, text/markdown;q=0.9'})]:
  if pd.isna(d.loc[i,comp]):
   item=result(kind,url)
   if item:
    # A Markdown response is a page-document observation, not a root fallback.
    aligned=kind!='markdown' or document_key(item['response'].get('url'))==document_key(anchor)
    if aligned:
     used=add(i,comp,item['value'],item['source'],'targeted_resource',item['reason'],item.get('observed_utc'),item.get('detail'))
     if used and kind=='llms':d.loc[i,'llms_estimated_tokens']=item['detail'].get('estimated_tokens')
   else:request(kind,url,headers)
 if any(pd.isna(d.loc[i,k]) for k in ['robots_present','retrieval_allowed','content_signal']):
  url=(o or '')+'/robots.txt'
  if not result('robots',url):request('robots',url,{'Accept':'text/plain'})
 if pd.isna(d.loc[i,'sitemap']):
  urls=[(o or '')+p for p in SITEMAP_PATHS]
  declared=(sitemap_discovery.get(o) or {}).get('detail') or []
  if direct_robot:
   declared=list(dict.fromkeys(direct_robot['detail'].get('sitemaps',[])+declared))
  urls += [x for x in declared if origin(x)==o][:4]
  external_declared=any(origin(x)!=o for x in declared)
  vals=[];items=[];pending=[]
  for url in dict.fromkeys(urls):
   item=result('sitemap',url);vals.append(item['value'] if item else None)
   if item:items.append(item)
   else:pending.append(url)
  if external_declared:vals.append(None)
  value=tri_or(vals)
  if value is None:
   for url in pending:request('sitemap',url,{'Accept':'application/xml, text/xml;q=0.9, */*;q=0.1'})
  d.loc[i,'external_sitemap_declared_unverified']=external_declared and value!=1
  if value is not None:add(i,'sitemap',value,'; '.join(x['source'] for x in items),
       'targeted_resource' if any('resource_checks' in x['source'] or 'resource_retry_checks' in x['source'] for x in items) else 'archive_endpoint_union',
       'finite_sitemap_panel_union',max([x.get('observed_utc') or '' for x in items],default=None))
 if pd.isna(d.loc[i,'protocol']):
  group_values=[];group_details=[];pending_protocol=[]
  for kind,name in [('mcp','mcpServerCard'),('api_catalog','apiCatalog'),('oauth','oauthDiscovery'),('protected_resource','oauthProtectedResource')]:
   item=root_index.get((o,name));value=item['value'] if item else None
   if value is None:
    paths=list(PROTOCOL_PATHS[kind])
    if kind=='protected_resource' and urlsplit(anchor).path not in ['','/']:paths.append('/.well-known/oauth-protected-resource'+urlsplit(anchor).path)
    vals=[];sources=[]
    for suffix in paths:
     url=(o or '')+suffix;item=result(kind,url);vals.append(item['value'] if item else None)
     if item:sources.append(item['source'])
     else:pending_protocol.append((kind,url))
    value=tri_or(vals);group_details.append({'kind':kind,'sources':sources,'value':value})
   else:group_details.append({'kind':kind,'source':item['source'],'value':value})
   group_values.append(value)
  web=d.loc[i,'webmcp_toolname'];web=None if pd.isna(web) else float(web)
  value=tri_or(group_values+[web]);protocol_rows[pid]=group_details
  if value is None:
   for kind,url in pending_protocol:request(kind,url,{'Accept':'application/linkset+json, application/json'} if kind=='api_catalog' else {'Accept':'application/json'})
  if value is not None:
   source=json.dumps(group_details,sort_keys=True)
   add(i,'protocol',value,source,'targeted_resource' if 'resource_checks' in source or 'resource_retry_checks' in source else 'archive_endpoint_union',
       'finite_protocol_panel_and_observed_webmcp_union',detail=group_details)

# Recompute dependent outcomes from the actual policy evidence used, never from
# missing-as-zero or stale archetype labels.
for i,row in d.iterrows():
 pid=row.page_id;permissions=policy_rows.get(pid,{}).get('permissions') or {}
 vals={k:None if pd.isna(row[k]) else float(row[k]) for k in WEIGHTS}
 d.loc[i,'functional_accessibility']=tri_and([vals['access_http'],vals['retrieval_allowed'],None if vals['ssr_ratio'] is None else float(vals['ssr_ratio']>=.5)])
 d.loc[i,'functional_user_fetcher_sensitivity']=tri_and([vals['access_http'],tri_and([permissions.get(k) for k in ['chatgpt-user','claude-user','perplexity-user']]),None if vals['ssr_ratio'] is None else float(vals['ssr_ratio']>=.5)])
 d.loc[i,'all_retrieval_blocked']=float(all(permissions.get(k)==0 for k in RETRIEVAL)) if permissions else None
 if not permissions:label='unknown'
 elif vals['retrieval_allowed']==0:
  label='some_plan_tokens_blocked_on_path'
  if all(permissions.get(k)==0 for k in RETRIEVAL):label='all_plan_tokens_blocked_on_path'
 else:
  label='retrieval_allowed_training_blocked_on_path' if all(permissions.get(k)==0 for k in TRAINING) else 'retrieval_allowed_training_mixed_on_path' if any(permissions.get(k)==0 for k in TRAINING) else 'plan_and_training_tokens_allowed_on_path'
 # Preserve the more detailed baseline wildcard/named labels where no policy changed.
 if (pid,'retrieval_allowed') in cell_source:d.loc[i,'policy_class']=label

d.to_csv(OUT/'recovered_measurements.csv',index=False)
pd.DataFrame(ledger).to_csv(OUT/'recovery_changes.csv',index=False)
pd.DataFrame(attempts).to_csv(OUT/'targeted_attempts.csv',index=False)
dump('recovered_policy_evidence.json',policy_rows);dump('recovered_protocol_evidence.json',protocol_rows)
dump('targeted_evidence_manifest.json',{'files':files,'website_scans_repeated':0,'lighthouse_scans':0,'cloudflare_scans':0})
dump('resource_jobs.json',list(request_jobs.values()))
dump('resource_transport_deferrals.json',transport_deferred)
summary={'baseline_complete':int(baseline[list(WEIGHTS)].notna().all(axis=1).sum()),'archive_complete':json.loads((OUT/'archive_summary.json').read_text())['archive_complete'],
 'recovered_complete':int(d[list(WEIGHTS)].notna().all(axis=1).sum()),'recovered_cells':len(ledger),'changes_by_stage':dict(Counter(x['stage'] for x in ledger)),
 'remaining_missing':{k:int(d[k].isna().sum()) for k in WEIGHTS},'resource_jobs_not_yet_attempted':len(request_jobs),
 'access_conflict_urls':int(d.recovery_access_conflict.sum()),'destination_changed_urls':int(d.recovery_destination_changed.sum()),'completed_page_jobs':len(list((OUT/'page_checks/sites').glob('*.json')))}
dump('recovery_summary.json',summary);print(json.dumps(summary,indent=2))

"""Freeze a complete cell-level decision ledger, residual gaps and source sensitivities."""
import csv
import gzip
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from composite_measures import WEIGHTS, score, document_key, origin

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/composite_recovery_2026_11_28'
BASE=ROOT/'outputs/analysis_2026_11_28';PAGE=ROOT/'expanded_audit/runs/pages_full_v2'
base=pd.read_csv(BASE/'composite_measurements.csv').set_index('page_id')
d=pd.read_csv(OUT/'recovered_measurements.csv');changes=pd.read_csv(OUT/'recovery_changes.csv')
changed={(r.page_id,r.component):r for _,r in changes.iterrows()}
corrections=pd.read_csv(OUT/'baseline_corrections.csv');allowed={(r.page_id,r.component) for _,r in corrections.iterrows()}
correction_lookup={(r.page_id,r.component):r for _,r in corrections.iterrows()}
page=pd.read_csv(PAGE/'page_metrics.csv').set_index('page_id')
vendors=pd.read_csv(ROOT/'outputs/page_vendor_results/page_vendor_metrics.csv').set_index('page_id')
frame={r['page_id']:r for r in json.loads((ROOT/'expanded_audit/config/pages/frame.json').read_text())}
assert d.page_id.is_unique and len(d)==len(base)==1204
assert not changes.duplicated(['page_id','component']).any()
cache={};hashes={};provenance=[];gaps=[];url_rows=[]

def valid(x):return isinstance(x,str) and bool(x) and x!='nan'
def paths(source):
 if not valid(source):return []
 if source.startswith(('[','{')):
  try:
   x=json.loads(source)
   def walk(z):
    if isinstance(z,dict):
     return sum((walk(v) for v in z.values()),[])
    if isinstance(z,list):return sum((walk(v) for v in z),[])
    if isinstance(z,str):return paths(z)
    return []
   return list(dict.fromkeys(walk(x)))
  except ValueError:return []
 return [p for p in source.split('; ') if Path(p).is_file() and 'credentials' not in p.lower()]
def load(p):
 if p not in cache:
  b=Path(p).read_bytes();hashes[p]=hashlib.sha256(b).hexdigest();cache[p]=json.loads(gzip.decompress(b) if p.endswith('.gz') else b)
 return cache[p]
def utc(p):
 x=load(p);s=x.get('finished_utc') or x.get('started_utc') or (x.get('task') or {}).get('time')
 try:return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc).isoformat() if s else None
 except (ValueError,TypeError):return None
def is_direct(p):return str(OUT) in p and any(s in p for s in ['/page_checks/','/page_retry_checks/','/resource_checks','/resource_retry_checks'])
structural=defaultdict(list)
for r in json.loads((OUT/'structural_exclusions.json').read_text()):
 for k in r['components']:structural[(r['page_id'],k)].append(r['reason'])
dns_deferrals=defaultdict(list)
for r in json.loads((OUT/'resource_transport_deferrals.json').read_text()):dns_deferrals[r['page_id']].append(r)
attempts=pd.read_csv(OUT/'targeted_attempts.csv').to_dict('records')
attempt_by_source={r.get('source'):r for r in attempts if r.get('kind')!='page'}
protocol_evidence=json.loads((OUT/'recovered_protocol_evidence.json').read_text())
attempt_by_page=defaultdict(list)
for r in attempts:
 if valid(r.get('page_id')):attempt_by_page[r['page_id']].append(r)
resource_by_page=defaultdict(list)
for directory in sorted(OUT.glob('resource_checks*'))+sorted(OUT.glob('resource_retry_checks*')):
 for p in (directory/'sites').glob('*.json'):
  rec=load(str(p))
  for pid in rec.get('page_ids',[]):resource_by_page[pid].append((str(p),rec))
kind_for={'robots_present':{'robots'},'retrieval_allowed':{'robots'},'content_signal':{'robots'},
          'sitemap':{'sitemap','robots'},'llms_within_ceiling':{'llms'},'markdown':{'markdown'},
          'protocol':{'mcp','api_catalog','oauth','protected_resource'}}

for _,r in d.iterrows():
 pid=r.page_id;original=base.loc[pid];p=page.loc[pid];v=vendors.loc[pid]
 direct_n=archive_n=0;times=[];doc_keys=set();http_statuses=set();missing=[]
 for k in WEIGHTS:
  value=None if pd.isna(r[k]) else float(r[k]);old=None if pd.isna(original[k]) else float(original[k])
  if old is not None and (pid,k) not in allowed:
   assert value is not None and math.isclose(value,old,abs_tol=1e-12),(pid,k,'baseline_changed')
  if value is not None:assert 0<=value<=1,(pid,k,value)
  entry=changed.get((pid,k));source_refs=[];stage='baseline';reason='retained_determinate_baseline_observation'
  if entry is not None:
   source_refs=paths(entry.source);stage=entry.stage;reason=entry.reason
   if k in ['ssr_ratio','temporal'] and valid(entry.detail_json):
    detail=json.loads(entry.detail_json)
    if isinstance(detail,dict) and 'source_clients' in detail:source_refs+=paths(json.dumps({'source_clients':detail['source_clients']}))
  elif value is not None:
   own=str(PAGE/'sites'/f'{pid}.json')
   if k in ['access_http','html_efficiency','ssr_ratio','healthcare_jsonld','semantic_controls','canonical','temporal']:source_refs=[own]
   elif k in ['link_header','markdown']:source_refs=paths(v['cloudflare.raw_result_file'])
   elif k=='llms_within_ceiling':source_refs=paths(original.get('llms_source_file'))
   else:source_refs=paths(original.get('origin_source_file'))
   if k=='protocol':source_refs+=[own]
  source_refs=list(dict.fromkeys(source_refs))
  if (pid,k) in allowed and entry is None:
   correction=correction_lookup[(pid,k)]
   stage='archived_coding_correction';reason=correction.reason;source_refs=paths(correction.source)
  if k=='protocol' and value==0:
   browser_change=changed.get((pid,'healthcare_jsonld'))
   source_refs+=paths(browser_change.source) if browser_change is not None else [str(PAGE/'sites'/f'{pid}.json')]
   source_refs=list(dict.fromkeys(source_refs))
  observed=[utc(x) for x in source_refs];observed=[x for x in observed if x]
  direct=any(is_direct(x) for x in source_refs)
  if value is not None:
   assert source_refs,(pid,k,'missing_provenance')
   times+=observed;direct_n+=int(direct);archive_n+=int(entry is not None and not direct)
   for source in source_refs:
    raw=load(source)
    if k in ['access_http','html_efficiency','ssr_ratio']:
     h=raw.get('http') or {};u=h.get('url')
     if document_key(u):doc_keys.add(document_key(u))
     if h.get('status') is not None:http_statuses.add(h['status'])
     if k=='ssr_ratio' and document_key((raw.get('browser') or {}).get('url')):doc_keys.add(document_key(raw['browser']['url']))
    elif k in ['healthcare_jsonld','semantic_controls','canonical']:
     u=(raw.get('browser') or {}).get('url')
     if document_key(u):doc_keys.add(document_key(u))
    elif k in ['link_header','markdown']:
     u=((raw.get('http') or {}).get('url') if raw.get('kind')=='page' else (raw.get('response') or {}).get('url')) if is_direct(source) else (raw.get('page') or {}).get('url')
     if not is_direct(source):
      ar=(raw.get('meta') or {}).get('processors',{}).get('agentReadiness') or {}
      checks={name:c for g in (ar.get('checks') or {}).values() for name,c in g.items()}
      check=checks.get('linkHeaders' if k=='link_header' else 'markdownNegotiation') or {}
      events=[e for e in check.get('evidence',[]) if e.get('action')=='fetch' and document_key((e.get('request') or {}).get('url'))==document_key(r.get('recovery_document_url'))]
      if events:u=(events[-1].get('response') or {}).get('redirectedTo') or (events[-1].get('request') or {}).get('url')
     if document_key(u):doc_keys.add(document_key(u))
   state='measured_zero' if value==0 else 'measured_positive' if value==1 else 'measured_fraction'
  else:
   missing.append(k);reason='unresolved_after_evidence_review';state='unknown'
   details=[]
   if (pid,k) in structural:
    reason='; '.join(structural[(pid,k)]);state='structural_or_definition_limited'
   elif bool(r.get('recovery_destination_changed',False)) and k in ['link_header','markdown','ssr_ratio','html_efficiency','healthcare_jsonld','semantic_controls','canonical','temporal']:
    reason='new_destination_does_not_match_retained_document';state='scope_mismatch'
   relevant=[x for x in resource_by_page[pid] if x[1]['kind'] in kind_for.get(k,set())]
   statuses=[];errors=[]
   for source,rec in relevant:
    res=rec.get('response') or {};statuses.append(res.get('status'))
    if res.get('error'):errors.append(res['error'].split('\n')[0])
    source_refs.append(source)
   if relevant:
    if any(s in [401,403,429] for s in statuses):reason='resource_access_denied_or_rate_limited';state='access_limited'
    elif any(isinstance(s,int) and s>=500 for s in statuses):reason='resource_server_error';state='transport_or_server_limited'
    elif errors:reason='resource_network_or_TLS_failure';state='transport_or_server_limited'
    else:reason='resource_representation_or_panel_inconclusive'
    decisions=[{'requested_url':rec['url'],'final_url':(rec.get('response') or {}).get('url'),
       'status':(rec.get('response') or {}).get('status'),'decision':attempt_by_source.get(source,{}).get('reason')}
       for source,rec in relevant]
    details.append({'resource_statuses':statuses,'resource_errors':errors,'endpoint_decisions':decisions})
   if k=='protocol' and not relevant and pd.isna(r.get('webmcp_toolname')):
    reason='archived_manifest_evidence_insufficient_without_browser_WebMCP_observation';state='definition_limited'
    detail=protocol_evidence.get(pid,[]);details.append({'archived_protocol_groups':detail})
    source_refs+=paths(json.dumps(detail))
    if valid(r.get('recovery_page_record')):source_refs.append(r.recovery_page_record)
   # Scope/definition exclusions take priority over incidental network failures.
   if (pid,k) in structural:
    reason='; '.join(structural[(pid,k)]);state='structural_or_definition_limited'
   elif bool(r.get('recovery_destination_changed',False)) and k in ['link_header','markdown','ssr_ratio','html_efficiency','healthcare_jsonld','semantic_controls','canonical','temporal']:
    reason='new_destination_does_not_match_retained_document';state='scope_mismatch'
   elif k=='sitemap' and r.get('external_sitemap_declared_unverified') is True:
    reason='external_declared_sitemap_not_in_same_origin_panel';state='definition_limited'
   elif k=='protocol' and pd.isna(r.get('webmcp_toolname')) and relevant and all((x[1].get('response') or {}).get('status') in [404,410] for x in relevant):
    reason='manifest_panel_negative_but_browser_WebMCP_unobserved';state='definition_limited'
   if dns_deferrals[pid] and k in kind_for:
    reason='requested_hostname_DNS_ENOTFOUND';state='transport_or_server_limited';source_refs += [x['source'] for x in dns_deferrals[pid]]
   if not relevant and k not in kind_for and valid(r.get('recovery_page_record')):
    source_refs.append(r.recovery_page_record)
    if state=='unknown':
     h=r.get('recovery_http_state');b=r.get('recovery_browser_state')
     reason=f'unresolved_page_observation:http={h};browser={b}'
     state='transport_or_server_limited'
   if not frame[pid]['url_eligible']:
    state='invalid_or_nonweb_target';reason='invalid_or_nonweb_listed_address_not_requested'
   source_refs=list(dict.fromkeys(source_refs));observed=[utc(x) for x in source_refs if Path(x).is_file()];observed=[x for x in observed if x]
   gaps.append({'page_id':pid,'listed_url':r.listed_url,'component':k,'state':state,'reason':reason,
                'source_files_json':json.dumps(source_refs),'details_json':json.dumps(details,sort_keys=True)})
  provenance.append({'page_id':pid,'listed_url':r.listed_url,'component':k,'weight':WEIGHTS[k][1],
      'baseline_value':old,'value':value,'state':state,'stage':stage,'validation_reason':reason,
      'source_mode':'direct_study_client' if direct else 'archived_provider_or_technical' if value is not None else 'unresolved',
      'source_files_json':json.dumps(source_refs),'source_sha256_json':json.dumps([hashes.get(x) or hashlib.sha256(Path(x).read_bytes()).hexdigest() for x in source_refs]),
      'first_observed_utc':min(observed) if observed else None,'last_observed_utc':max(observed) if observed else None,
      'baseline_coding_correction':(pid,k) in allowed})
 values={k:None if pd.isna(r[k]) else float(r[k]) for k in WEIGHTS};result=score(values)
 conflict=bool(r.recovery_access_conflict) or len(http_statuses)>1
 coherent=len(doc_keys)<=1 and not conflict and not bool(r.recovery_destination_changed)
 row={'page_id':pid,'listed_url':r.listed_url,'baseline_complete':base.loc[pid,list(WEIGHTS)].notna().all(),
      'strict_composite':result['strict_composite'],'coverage_qualified_composite':result['coverage_qualified_composite'],
      'scope_qualified_strict_composite':result['strict_composite'] if coherent else None,
      'observed_points':result['observed_points'],'lower_bound':result['lower_bound'],'upper_bound':result['upper_bound'],
      'missing_component_count':len(missing),'missing_components':'; '.join(missing),'direct_component_count':direct_n,
      'archive_recovered_component_count':archive_n,'source_scope_consistent':coherent,'distinct_page_documents_in_sources':len(doc_keys),
      'http_status_disagreement_across_source_files':conflict,'destination_changed_in_targeted_check':bool(r.recovery_destination_changed),
      'first_component_observed_utc':min(times) if times else None,'last_component_observed_utc':max(times) if times else None}
 row['component_source_span_days']=(datetime.fromisoformat(max(times))-datetime.fromisoformat(min(times))).total_seconds()/86400 if times else None
 url_rows.append(row)

prov=pd.DataFrame(provenance);remaining=pd.DataFrame(gaps);urls=pd.DataFrame(url_rows)
assert len(prov)==1204*15 and not prov.duplicated(['page_id','component']).any()
assert prov.value.isna().sum()==len(remaining)
prov.to_csv(OUT/'component_provenance.csv',index=False)
remaining.to_csv(OUT/'unresolved_components.csv',index=False);urls.to_csv(OUT/'url_recovery_status.csv',index=False)
coverage=[]
arch=pd.read_csv(OUT/'archive_measurements.csv').set_index('page_id')
for k in WEIGHTS:
 rows=prov[prov.component.eq(k)]
 coverage.append({'component':k,'weight':WEIGHTS[k][1],'baseline_observed':int(base[k].notna().sum()),
   'archive_observed':int(arch[k].notna().sum()),'final_observed':int(d[k].notna().sum()),'remaining_unknown':int(d[k].isna().sum()),
   'direct_observed_cells':int(rows.source_mode.eq('direct_study_client').sum()),
   'coding_corrections':int(rows.baseline_coding_correction.sum())})
pd.DataFrame(coverage).to_csv(OUT/'component_recovery_coverage.csv',index=False)
run_summaries=[];unique_jobs=set()
for directory in [OUT/'page_checks',*sorted(OUT.glob('resource_checks*')),*sorted(OUT.glob('resource_retry_checks*')), *sorted(OUT.glob('page_retry_checks*'))]:
 if not (directory/'manifest.json').exists():continue
 m=json.loads((directory/'manifest.json').read_text());records=list((directory/'sites').glob('*.json'))
 for f in records:
  rec=load(str(f));key=rec['job_id'];assert key not in unique_jobs,(key,'repeated_job');unique_jobs.add(key)
 run_summaries.append({'run':directory.name,'planned_jobs':m['job_count'],'completed_records':len(records),
     'started_utc':m['started_utc'],'finished_utc':m.get('finished_utc'),'lighthouse_scans':m['lighthouse_scans'],'cloudflare_scans':m['cloudflare_scans']})
required=set()
for jobs_file in [OUT/'page_jobs.json',OUT/'resource_jobs_frozen.json',*sorted(OUT.glob('resource_followup_jobs*_frozen.json')),*sorted(OUT.glob('page_retry_jobs*_frozen.json')),*sorted(OUT.glob('resource_retry_jobs*_frozen.json'))]:
 if jobs_file.exists():required.update(j['job_id'] for j in json.loads(jobs_file.read_text()) if origin(j['url']))
collection_complete=required.issubset(unique_jobs)
if not collection_complete and '--allow-partial' not in sys.argv:
 raise RuntimeError(f'{len(required-unique_jobs)} valid planned jobs are unfinished. Use --allow-partial only for diagnostics; no final analysis should use a partial collection.')
summary={'urls':1204,'components_per_url':15,'baseline_complete':int(urls.baseline_complete.sum()),
 'archive_complete':int(arch[list(WEIGHTS)].notna().all(axis=1).sum()),'final_complete':int(urls.strict_composite.notna().sum()),
 'scope_qualified_complete':int(urls.scope_qualified_strict_composite.notna().sum()),'coverage_qualified':int(urls.coverage_qualified_composite.notna().sum()),
 'remaining_unknown_cells':len(remaining),'remaining_incomplete_urls':int(urls.missing_component_count.gt(0).sum()),
 'unknown_states':remaining.state.value_counts().to_dict(),'coding_corrections':len(corrections),
 'direct_component_cells':int(prov.source_mode.eq('direct_study_client').sum()),
 'newly_complete':int((urls.strict_composite.notna() & ~urls.baseline_complete).sum()),
 'baseline_complete_lost':int((urls.strict_composite.isna() & urls.baseline_complete).sum()),
 'transport_limited_urls':int(remaining[remaining.state.eq('transport_or_server_limited')].page_id.nunique()),
 'run_summaries':run_summaries,'collection_complete':collection_complete,'unfinished_valid_jobs':len(required-unique_jobs),'lighthouse_scans_repeated':0,'cloudflare_scans_repeated':0,
 'original_scores_preserved_except_documented_corrections':True,'unknowns_imputed_as_zero':False}
(OUT/'final_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
# Preserve all original and supplemental input hashes, and hash the processing code.
evidence=json.loads((OUT/'archive_evidence_manifest.json').read_text())['files']
evidence.update(json.loads((OUT/'targeted_evidence_manifest.json').read_text())['files']);evidence.update(hashes)
for name in ['recovery_resources.py','recovery_html.py','recover_composite_archives.py','prepare_targeted_recovery.py','apply_composite_recovery.py','finalize_composite_recovery.py','composite_measures.py']:
 file=ROOT/'analysis'/name;evidence[str(file)]=hashlib.sha256(file.read_bytes()).hexdigest()
for file in [OUT/'targeted_protocol.json',OUT/'measurement_amendment_01.json',ROOT/'expanded_audit/targeted_composite.mjs']:
 evidence[str(file)]=hashlib.sha256(file.read_bytes()).hexdigest()
(OUT/'recovery_evidence_manifest.json').write_text(json.dumps({'files':evidence,'file_count':len(evidence),'source_selection':'frozen baseline + deterministic archival supplement + targeted missing-component wave','hash_scope':'Original archive bytes and new direct-check evidence; raw browser/session captures remain local.'},indent=2)+'\n')
print(json.dumps(summary,indent=2))

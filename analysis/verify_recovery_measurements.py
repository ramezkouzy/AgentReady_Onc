"""Verify recovery preservation, source hashes, independent extraction parity and method agreement."""
import hashlib,json,math,os,sys
from pathlib import Path
import pandas as pd
from composite_measures import WEIGHTS
from recovery_html import measure_site
from recovery_resources import LINK_RELS,parse_links
ROOT=Path(__file__).resolve().parents[1];REC=ROOT/'outputs/composite_recovery_2026_11_28';BASE=ROOT/'outputs/analysis_2026_11_28'
b=pd.read_csv(BASE/'composite_measurements.csv').set_index('page_id');d=pd.read_csv(REC/'recovered_measurements.csv').set_index('page_id')
c=pd.read_csv(REC/'baseline_corrections.csv');exceptions={(r.page_id,r.component) for _,r in c.iterrows()}
assert len(exceptions)==54 and c.component.value_counts().to_dict()=={'temporal':41,'markdown':13}
compared=0
for pid in b.index:
 for k in WEIGHTS:
  if pd.notna(b.loc[pid,k]) and (pid,k) not in exceptions:
   assert pd.notna(d.loc[pid,k]) and math.isclose(b.loc[pid,k],d.loc[pid,k],abs_tol=1e-12),(pid,k)
   compared+=1
prov=pd.read_csv(REC/'component_provenance.csv');assert len(prov)==18060 and not prov.duplicated(['page_id','component']).any()
for _,r in prov.iterrows():
 v=d.loc[r.page_id,r.component];assert (pd.isna(v) and pd.isna(r.value)) or math.isclose(v,r.value,abs_tol=1e-12)
 if pd.notna(v):assert json.loads(r.source_files_json) and len(json.loads(r.source_files_json))==len(json.loads(r.source_sha256_json))
assert prov.value.isna().sum()==len(pd.read_csv(REC/'unresolved_components.csv'))
hashes=json.loads((REC/'recovery_evidence_manifest.json').read_text())['files'];old=json.loads((BASE/'composite_evidence_manifest.json').read_text())['files'];allhashes={**old,**hashes}
for path,sha in allhashes.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
core=['access_http','html_efficiency','ssr_ratio','healthcare_jsonld','semantic_controls','canonical','temporal'];core_compared=0;amended=[]
for pid,row in b.iterrows():
 path=ROOT/'expanded_audit/runs/pages_full_v2/sites'/f'{pid}.json';values,_=measure_site(json.loads(path.read_text()),path.parent.parent)
 for k in core:
  if pd.notna(row[k]) and k in values:
   if not math.isclose(row[k],values[k],abs_tol=1e-12):amended.append((pid,k));assert (pid,k) in exceptions and k=='temporal'
   else:core_compared+=1
assert len(amended)==41
seen={}
for path in sorted(Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw').glob('*/cloudflare/*.json')):
 raw=json.loads(path.read_text());checks={k:v for g in ((raw.get('meta') or {}).get('processors',{}).get('agentReadiness',{}).get('checks') or {}).values() for k,v in g.items()};check=checks.get('linkHeaders') or {}
 for event in check.get('evidence',[]):
  res=event.get('response') or {};url=(event.get('request') or {}).get('url');s=res.get('status')
  if event.get('action')!='fetch' or not isinstance(s,int) or not 200<=s<300 or check.get('status') not in ['pass','fail']:continue
  value=bool(any(LINK_RELS&set(x['rels']) for x in parse_links((res.get('headers') or {}).get('link',''),url)));expected=check['status']=='pass'
  assert value==expected,(path,url);seen[((raw.get('task') or {}).get('uuid'),url)]=(expected,str(path))
assert len(seen)==561 and sum(x[0] for x in seen.values())==84
summary=json.loads((REC/'final_summary.json').read_text());assert summary['collection_complete'] and summary['unfinished_valid_jobs']==0
assert all(x['lighthouse_scans']==x['cloudflare_scans']==0 for x in summary['run_summaries'])
result={'retained_baseline_cells_verified':compared,'documented_corrections':len(exceptions),'cell_ledger_rows':len(prov),'raw_input_hashes_verified':len(allhashes),'unchanged_core_extraction_values':core_compared,'intentional_temporal_extraction_corrections':len(amended),'link_header_internal_agreement':{'unique_paired_observations':len(seen),'positive':84,'negative':477,'disagreements':0,'external_validation':False},'collection_complete':True,'completed_lighthouse_or_cloudflare_scans_repeated':0}
(REC/'measurement_verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

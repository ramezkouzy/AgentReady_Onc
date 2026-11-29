"""Independent comparator arithmetic, frozen-client, completion and provenance checks."""
import argparse,gzip,hashlib,json,os
from pathlib import Path
import numpy as np
import pandas as pd
from composite_measures import WEIGHTS
ROOT=Path(__file__).resolve().parents[1];B=Path(os.environ.get('ARO_COMPARATOR_BUNDLE',ROOT/'outputs/comparator_panels_2026_11_28')).resolve();O=Path(os.environ.get('ARO_COMPARATOR_OUT',B)).resolve()
p=argparse.ArgumentParser();p.add_argument('--archives',action='store_true');a=p.parse_args()
plan=json.loads((B/'analysis_plan.json').read_text());summary=json.loads((O/'analysis_summary.json').read_text());d=pd.read_csv(B/'comparator_url_measurements.csv');ledger=pd.read_csv(B/'comparator_component_provenance.csv');core=pd.read_csv(B/'core_client_comparison.csv')
assert len(d)==52 and d.page_id.is_unique and len(ledger)==780 and not ledger.duplicated(['page_id','component']).any()
assert d.groupby('panel').size().to_dict()==plan['panel_sizes'];assert len(core)==1232 and core.page_id.is_unique
weights=np.array([v[1] for v in WEIGHTS.values()]);x=d[list(WEIGHTS)].to_numpy(float);known=np.isfinite(x);assert np.nanmin(x)>=0 and np.nanmax(x)<=1
earned=np.nan_to_num(x,nan=0)@weights;available=known@weights
assert np.allclose(earned,d.lower_bound) and np.allclose(earned+100-available,d.upper_bound)
assert d.strict_composite.notna().eq(available==100).all();assert np.allclose(d.loc[available==100,'strict_composite'],earned[available==100])
mask=np.array([k!='healthcare_jsonld' for k in WEIGHTS]);complete=known[:,mask].all(axis=1)
assert d.sector_neutral_composite.notna().eq(complete).all();assert np.allclose(d.loc[complete,'sector_neutral_composite'],(np.nan_to_num(x,nan=0)[:,mask]@weights[mask]*100/92)[complete])
for _,r in ledger.iterrows():
 value=d.set_index('page_id').loc[r.page_id,r.component];assert (pd.isna(value) and pd.isna(r.value)) or np.isclose(value,r.value,atol=1e-12)
 assert r.reason and json.loads(r.source_files_json) if pd.notna(value) else True
cs=pd.read_csv(O/'core_client_summary.csv')
for _,r in cs.iterrows():
 g=core[core.panel.eq(r.panel)]
 if r.scope=='root_requests':g=g[~g.listed_has_path_or_query]
 if r.scope=='path_or_query_requests':g=g[g.listed_has_path_or_query]
 v=g[r.metric];assert len(g)==r.frame_urls and v.notna().sum()==r.determinate and v.eq(1).sum()==r.positive and v.isna().sum()==r.unknown
assert summary['collection_complete'] and summary['planned_resource_jobs']==summary['completed_resource_records']
archive_files=0;runtime_match=None
if a.archives:
 original=json.loads((ROOT/'expanded_audit/runs/pages_full_v2/manifest.json').read_text());new=json.loads((B/'core/manifest.json').read_text())
 assert all(new[k]==original[k] for k in ['fingerprint','code_sha256','protocol_sha256','chrome','node','user_agent']);runtime_match=True
 for rel,sha in plan['code_sha256'].items():assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==sha,rel
 expected={j['job_id'] for name in ['resource_jobs.json','discovered_sitemap_jobs.json'] for j in json.loads((B/name).read_text())}
 jobs=[];evidence={}
 for directory in [B/'core',*sorted(B.glob('resources*'))]:
  for file in (directory/'sites').glob('*.json'):
   record=json.loads(file.read_text())
   if directory.name!='core':jobs.append(record['job_id'])
   for client in ['http','browser','response']:
    for val in (record.get(client) or {}).values():
     if isinstance(val,dict) and 'path' in val and 'sha256' in val:
      body=gzip.decompress((directory/val['path']).read_bytes());assert hashlib.sha256(body).hexdigest()==val['sha256']
  for file in directory.rglob('*'):
   if file.is_file():evidence[str(file)]=hashlib.sha256(file.read_bytes()).hexdigest()
 assert len(jobs)==len(set(jobs)) and set(jobs)==expected
 for rel in plan['code_sha256']:evidence[str(ROOT/rel)]=hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
 (B/'evidence_manifest.json').write_text(json.dumps({'files':evidence,'raw_archives_included_in_portable_package':False},indent=2)+'\n');archive_files=len(evidence)
 # The oncology score source remains byte-for-byte unchanged.
 repository=ROOT/'github_release/AgentReady_Onc';manifest=json.loads((repository/'manifest.json').read_text())
 for name in ['composite_url_scores.csv','composite_program_scores.csv','composite_measurements.csv']:
  key='results/2026-11-28-recovered/'+name;assert hashlib.sha256((ROOT/'outputs/analysis_2026_11_28_recovered'/name).read_bytes()).hexdigest()==manifest['files'][key]['sha256']
result={'comparator_urls':52,'provenance_cells':780,'core_comparison_addresses':1232,'all_score_bounds_and_strict_neutral_arithmetic_verified':True,'summary_denominators_independently_verified':True,'collection_complete':True,'exact_original_core_runtime_fingerprint_match':runtime_match,'raw_evidence_files_hashed':archive_files,'oncology_original_scores_unchanged':True if a.archives else None,'lighthouse_scans':0,'cloudflare_scans':0,'raw_archive_check':bool(a.archives)}
(O/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

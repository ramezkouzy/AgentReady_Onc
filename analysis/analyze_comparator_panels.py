"""Offline comparator analysis from frozen study-client evidence, with explicit unknowns."""
import argparse,gzip,hashlib,json,math
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
import pandas as pd
from statsmodels.stats.proportion import proportion_confint
from comparator_measurements import interpret_core,endpoint_records,components
from composite_measures import WEIGHTS
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/comparator_panels_2026_11_28'
p=argparse.ArgumentParser();p.add_argument('--allow-partial',action='store_true');args=p.parse_args()
frame=json.loads((OUT/'panel_frame.json').read_text());index,attempts=endpoint_records(sorted(OUT.glob('resources*')))
planned=json.loads((OUT/'resource_jobs.json').read_text())
if (OUT/'discovered_sitemap_jobs.json').exists():planned+=json.loads((OUT/'discovered_sitemap_jobs.json').read_text())
observed={r['source'].rsplit('/',1)[-1][:-5] for r in attempts};complete=all(j['job_id'] in observed for j in planned)
if not args.allow_partial:assert complete,'Resource collection incomplete'
records=[];ledger=[];core_rows=[]
for target in frame:
 file=OUT/'core/sites'/f"{target['page_id']}.json";r=json.loads(file.read_text());core=interpret_core(r,OUT/'core');v,decisions=components(core,index)
 base={k:target[k] for k in ['page_id','panel','name','target_url','subtype','organization_cluster','listed_has_path_or_query']}
 records.append({**base,**core,**v,'evidence_mode':'new_frozen_client_and_direct_resources'})
 core_rows.append({**base,**core,'evidence_mode':'identical_frozen_core_client'})
 for k in WEIGHTS:
  d=decisions[k];ledger.append(dict(page_id=target['page_id'],panel=target['panel'],component=k,value=v[k],weight=WEIGHTS[k][1],reason=d['reason'],source_files_json=json.dumps(d['sources']),detail_json=json.dumps(d,sort_keys=True)))
comparators=pd.DataFrame(records);comparators.to_csv(OUT/'comparator_url_measurements.csv',index=False);pd.DataFrame(ledger).to_csv(OUT/'comparator_component_provenance.csv',index=False)
pd.DataFrame([{k:(json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v) for k,v in r.items()} for r in attempts]).to_csv(OUT/'comparator_endpoint_decisions.csv',index=False)
# Preserve frozen original core observations, not later best-available outcomes.
oncology=pd.read_csv(ROOT/'outputs/analysis_2026_11_28_recovered/composite_url_scores.csv').sort_values('page_id').dropna(subset=['normalized_request_url']).drop_duplicates('normalized_request_url').copy();assert len(oncology)==1180
original_dir=ROOT/'expanded_audit/runs/pages_full_v2'
onco_direct_index,onco_attempts=endpoint_records([ROOT/'outputs/composite_recovery_2026_11_28/page_checks',*sorted((ROOT/'outputs/composite_recovery_2026_11_28').glob('resource_checks*'))])
onco_direct=[];overlap=[]
for _,row in oncology.iterrows():
 file=original_dir/'sites'/f'{row.page_id}.json';raw=json.loads(file.read_text());core=interpret_core(raw,original_dir);req=row.normalized_request_url;u=urlsplit(req);nonroot=(u.path not in ['', '/']) or bool(u.query)
 core_rows.append({'page_id':row.page_id,'panel':'oncology_programs','name':row.listed_url,'target_url':req,'organization_cluster':row.cluster_id,'listed_has_path_or_query':nonroot,**core,'evidence_mode':'identical_frozen_core_client'})
 # Direct-only endpoint sensitivity. Most addresses lack full direct endpoint
 # panels because only their previously missing variables were followed up.
 v,_=components(core,onco_direct_index);onco_direct.append({'page_id':row.page_id,'target_url':req,'panel':'oncology_programs_direct_only',**v})
 if req in set(comparators.target_url):overlap.append(row.page_id)
core=pd.DataFrame(core_rows);core.to_csv(OUT/'core_client_comparison.csv',index=False);pd.DataFrame(onco_direct).to_csv(OUT/'oncology_direct_only_measurements.csv',index=False)
oncology['panel']='oncology_programs_best_available';oncology['target_url']=oncology.normalized_request_url;oncology['listed_has_path_or_query']=[urlsplit(x).path not in ['', '/'] or bool(urlsplit(x).query) for x in oncology.target_url]
neutral=[k for k in WEIGHTS if k!='healthcare_jsonld'];mask=oncology[neutral].notna().all(axis=1)
oncology['sector_neutral_composite']=np.where(mask,sum(oncology[k]*WEIGHTS[k][1] for k in neutral)*100/92,np.nan)
combined=pd.concat([comparators,oncology,pd.DataFrame(onco_direct)],ignore_index=True);combined.to_csv(OUT/'component_comparison_inputs.csv',index=False)

summary={'panel_urls':52,'panel_sizes':comparators.panel.value_counts().to_dict(),'valid_normalized_oncology_urls':1180,'exact_requested_address_overlap_with_oncology':overlap,'planned_resource_jobs':len(planned),'completed_resource_records':len(attempts),'collection_complete':complete,'composite_complete_by_panel':comparators.groupby('panel').strict_composite.count().to_dict(),'lighthouse_scans':0,'cloudflare_scans':0,'interpretation':'Selected descriptive panels, not population samples or a verified high-traffic ranking. Core client is identical; oncology resource/composite comparisons remain mixed-wave/mixed-provider. Direct-only sensitivity has missing-variable selection and incomplete endpoint panels. No universal WAF, regulation-equivalence or clinical/task-performance claim.'}
(OUT/'measurement_summary.json').write_text(json.dumps(summary,indent=2,default=lambda x:int(x) if isinstance(x,np.integer) else float(x))+'\n')
import subprocess,sys
subprocess.run([sys.executable,str(ROOT/'analysis/summarize_comparator_panels.py')],check=True)

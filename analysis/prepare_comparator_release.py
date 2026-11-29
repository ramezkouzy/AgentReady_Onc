"""Add the completed comparator supplement to the existing private research package."""
import gzip,hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/comparator_panels_2026_11_28';DEST=ROOT/'github_release/AgentReady_Onc';DATA=Path('data/comparators/2026-11-28');RESULT=Path('results/comparators-2026-11-28')
assert json.loads((OUT/'analysis_summary.json').read_text())['collection_complete']
sources=json.loads((DEST/'snapshot_sources.json').read_text())
def copy(src,rel):
 dst=DEST/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);sources[str(rel)]={'source_path':str(src),'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest()}
inputs=['analysis_plan.json','panel_frame.json','panel_frame.csv','collection_frame.json','collect_protocol.json','targeted_protocol.json','resource_jobs.json','discovered_sitemap_jobs.json','core_client_comparison.csv','component_comparison_inputs.csv','comparator_url_measurements.csv','comparator_component_provenance.csv','comparator_endpoint_decisions.csv','oncology_direct_only_measurements.csv','measurement_summary.json','positive_protocol_evidence.json','evidence_manifest.json']
for name in inputs:copy(OUT/name,DATA/name)
results=['analysis_summary.json','core_client_summary.csv','component_comparison_summary.csv','comparator_score_summary.csv','paired_client_restrictions.csv','verification.json','comparator_report.html','methods.txt','render_verification.json']
for name in results:copy(OUT/name,RESULT/name)
for src in OUT.glob('figure_*'):
 if src.suffix in {'.png','.svg'}:copy(src,RESULT/'figures'/src.name)
for src in (ROOT/'analysis').glob('*comparator*.py'):copy(src,Path('analysis')/src.name)
copy(ROOT/'expanded_audit/render_comparator_report.mjs',Path('expanded_audit/render_comparator_report.mjs'))
def clean(x):
 if isinstance(x,dict):return {k:((v or '').split('\n')[0] if isinstance(v,str) and 'error' in k else clean(v)) for k,v in x.items() if k.lower() not in ['cookie','cookies','set-cookie','authorization','proxy-authorization']}
 if isinstance(x,list):return [clean(v) for v in x]
 return x
records=[]
for folder in ['core','resources','resources_sitemaps']:
 copy(OUT/folder/'manifest.json',DATA/'collection_manifests'/f'{folder}.json')
 for src in sorted((OUT/folder/'sites').glob('*.json')):
  raw=src.read_bytes();records.append({'original_source_file':str(src),'original_record_sha256':hashlib.sha256(raw).hexdigest(),'record':clean(json.loads(raw))})
(DEST/DATA/'direct_observations.jsonl.gz').write_bytes(gzip.compress(('\n'.join(json.dumps(x,sort_keys=True) for x in records)+'\n').encode(),mtime=0))
(DEST/'snapshot_sources.json').write_text(json.dumps(sources,indent=2)+'\n');print(json.dumps({'exported_transport_records':len(records),'measured_input_files':len(inputs),'result_files':len(results),'data_path':str(DATA),'results_path':str(RESULT)},indent=2))

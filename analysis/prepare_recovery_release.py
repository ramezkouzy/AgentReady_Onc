"""Export the completed recovery into the existing private research repository."""
import gzip,hashlib,json,shutil
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];DEST=ROOT/'github_release/AgentReady_Onc';REC=ROOT/'outputs/composite_recovery_2026_11_28';OUT=ROOT/'outputs/analysis_2026_11_28_recovered'
summary=json.loads((REC/'final_summary.json').read_text());assert summary['collection_complete']
sources=json.loads((DEST/'snapshot_sources.json').read_text())
# Existing source manifest uses a per-file dictionary.
if 'files' in sources:source_entries=sources['files']
else:source_entries=sources

def copy(source,target):
 target=DEST/target;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
 source_entries[str(target.relative_to(DEST))]={'source_path':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
for source in (ROOT/'analysis').glob('*.py'):copy(source,Path('analysis')/source.name)
for name in ['targeted_composite.mjs','build_analysis_workbook.mjs','render_analysis_report.mjs']:copy(ROOT/'expanded_audit'/name,Path('expanded_audit')/name)
for source in REC.iterdir():
 if source.is_file() and source.suffix in {'.csv','.json'}:copy(source,Path('data/recovery')/source.name)
for source in OUT.iterdir():
 if source.is_file() and source.suffix in {'.csv','.json','.xlsx','.html','.txt'} and source.name not in {'package_manifest.json'}:
  copy(source,Path('results/2026-11-28-recovered')/source.name)
 elif source.name.startswith('figure_') and source.suffix in {'.png','.svg'}:copy(source,Path('results/2026-11-28-recovered/figures')/source.name)
# Transport-level records are useful for an audit without publishing browser DOM,
# raw HTML or session material. Preserve original record hashes and all body refs.
def redacted(x):
 if isinstance(x,dict):return {k:(v.split('\n')[0] if isinstance(v,str) and ('error' in k) else redacted(v)) for k,v in x.items() if k.lower() not in {'cookie','cookies','set-cookie','authorization','proxy-authorization'}}
 if isinstance(x,list):return [redacted(v) for v in x]
 return x
records=[]
for directory in [REC/'page_checks',*sorted(REC.glob('resource_checks*'))]:
 for source in sorted((directory/'sites').glob('*.json')):
  raw=source.read_bytes();records.append({'original_source_file':str(source),'original_record_sha256':hashlib.sha256(raw).hexdigest(),'record':redacted(json.loads(raw))})
(DEST/'data/recovery/direct_observations.jsonl.gz').write_bytes(gzip.compress(('\n'.join(json.dumps(r,sort_keys=True) for r in records)+'\n').encode(),mtime=0))
for directory in [REC/'page_checks',*sorted(REC.glob('resource_checks*'))]:
 if (directory/'manifest.json').exists():copy(directory/'manifest.json',Path('data/recovery/collection_manifests')/(directory.name+'.json'))
(DEST/'snapshot_sources.json').write_text(json.dumps(sources,indent=2)+'\n')
print(json.dumps({'recovery_records':len(records),'summary':summary,'exported_path':str(DEST)},indent=2))

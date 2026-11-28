"""Rebuild the recovery analysis offline from frozen exported measurements."""
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--out',type=Path,default=ROOT/'outputs/analysis_2026_11_28_recovered')
p.add_argument('--inputs',type=Path,default=ROOT/'outputs/analysis_2026_11_28/inputs')
p.add_argument('--baseline',type=Path,default=ROOT/'outputs/analysis_2026_11_28')
p.add_argument('--recovery',type=Path,default=ROOT/'outputs/composite_recovery_2026_11_28')
p.add_argument('--skip-base',action='store_true',help='Reuse an already verified base-analysis output in --out')
a=p.parse_args();out=a.out.resolve();base=a.baseline.resolve();rec=a.recovery.resolve();inputs=a.inputs.resolve();out.mkdir(parents=True,exist_ok=True)
assert json.loads((rec/'final_summary.json').read_text())['collection_complete']
env=dict(os.environ,ARO_INPUT_BUNDLE=str(inputs),ARO_ANALYSIS_OUT=str(out),ARO_RECOVERY_BUNDLE=str(rec),ARO_BASELINE_RESULTS=str(base),MPLCONFIGDIR=str(out/'.mplconfig'),XDG_CACHE_HOME=str(out/'.cache'))
def run(name):
 print(name,flush=True);subprocess.run([sys.executable,str(ROOT/'analysis'/name)],env=env,check=True,cwd=ROOT)
if not a.skip_base:
 for name in ['rerun_listed_urls.py','verify_listed_url_analysis.py']:run(name)
for name in ['composite_origin_features.csv','composite_bot_policies.csv']:shutil.copyfile(base/name,out/name)
shutil.copyfile(rec/'recovered_measurements.csv',out/'composite_measurements.csv')
spec=json.loads((base/'composite_scoring_spec.json').read_text())
spec.update(version='exploratory-composite-1.0-recovery-1.0',recovery_protocol='targeted_protocol.json',coding_corrections='measurement_amendment_01.json')
spec['assumptions'].update(
 root_source='Retain original determinate cells except 54 documented coding corrections; fill unresolved cells from latest matching production archive attempts and bounded later direct checks.',
 markdown='Target-page Accept text/markdown negotiation only. /index.md fallback remains unmeasured.',
 llms_token_estimator='ceil(original recorded worker content_length / 4), or ceil(new measured body bytes / 4). Approximate, not tokenizer output.',
 temporal='Presence of parseable Last-Modified from a measured raw HTTP or browser response, schema dateModified or a visible update date; not recency.',
 protocol='Provider checked manifests or direct finite endpoint panel with minimal JSON structure, plus observed WebMCP toolname. No full standards conformance claim.',
 source_time='Best available mixed-wave evidence from November 18–28, 2026; not a simultaneous rescan.')
(out/'composite_scoring_spec.json').write_text(json.dumps(spec,indent=2)+'\n')
e=json.loads((base/'composite_evidence_manifest.json').read_text());r=json.loads((rec/'recovery_evidence_manifest.json').read_text())
e['files'].update(r['files']);e['recovery']='Completed archive recovery and targeted direct checks; no new Lighthouse or Cloudflare scans'
(out/'composite_evidence_manifest.json').write_text(json.dumps(e,indent=2)+'\n')
for name in ['analyze_composite.py','verify_composite_analysis.py','present_listed_url_analysis.py','present_composite.py','analyze_recovery_addendum.py','present_recovery_addendum.py']:run(name)

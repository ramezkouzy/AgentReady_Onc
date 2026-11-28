"""Finish this collection's exports after both running vendor queues finish."""
import json
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent
OUT=ROOT/'outputs/listed_url_audit';OUT.mkdir(parents=True,exist_ok=True)
NODE='/Users/ramezkouzy/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node'
state={'started_utc':datetime.now(timezone.utc).isoformat(),'stage':'waiting_for_collectors','stages':[]}
def save():
    (OUT/'finalization.json').write_text(json.dumps(state,indent=2))
def complete(run):
    p=BASE/'runs'/run;manifest=json.loads((p/'manifest.json').read_text());frame=json.loads((p/'frame.json').read_text())
    if manifest.get('api_blocked'):raise RuntimeError(run+' stopped on an API error; no automatic resubmission')
    return bool(manifest.get('finished_utc')) and len(list((p/'sites').glob('*.json')))==len(frame)
def stage(name,command,optional=False):
    state['stage']=name;save();print(name,flush=True)
    started=datetime.now(timezone.utc).isoformat()
    with (OUT/(name+'.log')).open('w') as log:
        result=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
    state['stages'].append({'name':name,'started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),'returncode':result.returncode})
    save()
    if result.returncode and not optional:raise RuntimeError(name+' failed; inspect its log')
try:
    save()
    while not all(complete(r) for r in ['lighthouse_pages_delta_v1','cloudflare_pages_delta_v6']):
        if '--watch' not in sys.argv:raise RuntimeError('Vendor collectors are still running; use --watch to await them')
        time.sleep(15)
    stage('read_only_cloudflare_reconciliation',[NODE,str(BASE/'reconcile_cloudflare.mjs'),'--apply'],optional=True)
    stage('vendor_consolidation',['python3',str(BASE/'summarize_page_vendors.py')])
    stage('vendor_verification',['python3',str(BASE/'verify_page_vendors.py')])
    stage('vendor_workbook',[NODE,str(BASE/'build_vendor_workbook.mjs')])
    stage('result_package',['python3',str(BASE/'package_page_results.py')])
    state['stage']='complete';state['finished_utc']=datetime.now(timezone.utc).isoformat();save();print('All result files completed and verified.',flush=True)
except Exception as e:
    state['stage']='needs_attention';state['error']=str(e);state['finished_utc']=datetime.now(timezone.utc).isoformat();save();raise

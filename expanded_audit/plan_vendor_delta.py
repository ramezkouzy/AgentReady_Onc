"""Reuse exact submitted URLs, including failed attempts, before new tool scans.

Scheme/hostname case and empty root slash are normalized. Paths and queries
remain distinct. Fragment is excluded because it is not an HTTP request target.
No same-domain or redirect-destination match is treated as a completed URL scan.
"""
import csv
import gzip
import hashlib
import json
from collections import defaultdict,Counter
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,quote
BASE=Path(__file__).resolve().parent
OUT=BASE/'config/vendor_delta';OUT.mkdir(parents=True,exist_ok=True)
RAW=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw')
spec=json.loads((BASE/'config/pages/source_manifest.json').read_text())
SOURCE=Path(spec['source_directory'])
frame=json.loads((BASE/'config/pages/frame.json').read_text())
with (SOURCE/'websites.csv').open(newline='') as f:web=list(csv.DictReader(f))
def key(url):
    try:
        p=urlsplit(url)
        if p.scheme.lower() not in ['http','https'] or not p.hostname or p.username or p.password:return None
        host=p.hostname.lower().encode('idna').decode()
        if any(c.isspace() for c in host):return None
        port=p.port
        netloc=host+(':'+str(port) if port and not (p.scheme.lower()=='http' and port==80 or p.scheme.lower()=='https' and port==443) else '')
        return urlunsplit((p.scheme.lower(),netloc,quote(p.path or '/',safe="/:@-._~!$&'()*+,;=%"),p.query,''))
    except (ValueError,UnicodeError):return None
indices={'cloudflare':defaultdict(list),'lighthouse':defaultdict(list)}
for w in web:
    run='AC-2026-11-25' if w['block']=='AC' else 'T0-2026-11-18'
    cf=RAW/run/'cloudflare'/f"{w['origin_id']}_a1.json"
    if cf.is_file():
        r=json.loads(cf.read_text())
        assert r.get('task',{}).get('uuid')==w['cf_scan_uuid'],str(cf)
        submitted=r.get('task',{}).get('url')
        k=key(submitted or '')
        if k:indices['cloudflare'][k].append(dict(source_kind='original_project',source_file=str(cf),source_origin_id=w['origin_id'],
            submitted_url=submitted,scan_uuid=w['cf_scan_uuid'],observation_time=r.get('task',{}).get('time'),
            source_state=w['cf_scan_status'],source_scanner_blocked=w['cf_scanner_blocked'],source_score=w['cf_content_site_score']))
    attempt=int(float(w['lh_base_attempt'] or 1));suffix='' if attempt==1 else '.a'+str(attempt)
    worker=RAW/run/'lighthouse'/f"{w['origin_id']}{suffix}.worker.json"
    report=RAW/run/'lighthouse'/f"{w['origin_id']}{suffix}.json"
    if worker.is_file():
        r=json.loads(worker.read_text());submitted=r.get('requested_url');k=key(submitted or '')
        if k:indices['lighthouse'][k].append(dict(source_kind='original_project',source_file=str(worker),report_file=str(report) if report.exists() else '',source_origin_id=w['origin_id'],
            submitted_url=submitted,observation_time=r.get('started_utc'),source_state=r.get('outcome'),source_score=w['lh_accessibility']))
for tool,runs in [('cloudflare',['cloudflare_pages_pilot_v3','cloudflare_pages_full_v2']),('lighthouse',['lighthouse_pages_full_v1','lighthouse_pages_pilot_v3'])]:
    runs += [p.name for p in sorted((BASE/'runs').glob(tool+'_pages_delta_v*')) if p.is_dir()]
    for run in runs:
        for f in sorted((BASE/'runs'/run/'sites').glob('*.json')):
            r=json.loads(f.read_text())
            if r.get('state') in ['invalid_url','runner_error']:continue
            k=key(r.get('requested_url') or '')
            if not k:continue
            entry=dict(source_kind='current_session_completed',source_file=str(f),submitted_url=r['requested_url'],observation_time=r.get('started_utc') or r.get('submitted_utc'),source_state=r.get('state'))
            if tool=='cloudflare':entry['scan_uuid']=r.get('scan_uuid')
            indices[tool][k].append(entry)
# Planning during an unfinished API run must never schedule an accepted UUID
# as a fresh scan. Resume that run and retrieve its accepted report first.
for run in (BASE/'runs').glob('cloudflare_pages_*'):
    for f in (run/'submissions').glob('p-*.json'):
        submission=json.loads(f.read_text());k=key(submission.get('submitted_url') or '')
        if k and not indices['cloudflare'].get(k):
            raise SystemExit('An accepted Cloudflare scan still needs retrieval. Resume its run; no plans were rewritten: '+str(f))
plans={};summary={};pending=[]
for tool,index in indices.items():
    rows=[];todo=[];reused=[];scheduled={}
    for p in frame:
        k=key(p['target_url']);matches=index.get(k,[]) if k else []
        # Original retained base attempt wins; no selection by success/score.
        chosen=matches[0] if matches else None
        action='invalid_url' if not p['url_eligible'] else 'reuse_existing' if chosen else 'reuse_scheduled_url' if k in scheduled else 'new_scan_required'
        if action=='reuse_scheduled_url':chosen={'source_page_id':scheduled[k]}
        if action=='new_scan_required':scheduled[k]=p['page_id']
        row=dict(page_id=p['page_id'],listed_url=p['listed_url'],requested_url=p['target_url'],normalized_request_key=k,
            listed_has_path_or_query=p['listed_has_path_or_query'],action=action,source=chosen)
        rows.append(row)
        if action=='new_scan_required':todo.append(p)
        if action=='reuse_existing':reused.append(p['page_id'])
    plans[tool]=rows
    summary[tool]=dict(Counter(r['action'] for r in rows))
    summary[tool]['reuse_original_project']=sum(r['source'] is not None and r['source'].get('source_kind')=='original_project' for r in rows)
    summary[tool]['reuse_current_session']=sum(r['source'] is not None and r['source'].get('source_kind')=='current_session_completed' for r in rows)
    summary[tool]['new_nonroot_or_query_urls']=sum(p['listed_has_path_or_query'] for p in todo)
    summary[tool]['new_root_urls']=sum(not p['listed_has_path_or_query'] for p in todo)
    (OUT/(tool+'_plan.json')).write_text(json.dumps(rows,indent=2))
    (OUT/(tool+'_frame.json')).write_text(json.dumps(todo,indent=2))
    (OUT/(tool+'_reused_page_ids.json')).write_text(json.dumps(reused,indent=2))
    (OUT/(tool+'_no_request_page_ids.json')).write_text(json.dumps([r['page_id'] for r in rows if r['action']!='new_scan_required'],indent=2))
    with (OUT/(tool+'_reuse_plan.csv')).open('w',newline='') as f:
        fields=['page_id','listed_url','requested_url','action','source_kind','source_file','observation_time','source_state','source_origin_id','source_page_id']
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for row in rows:
            source=row['source'] or {}
            writer.writerow({k:row.get(k,source.get(k,'')) for k in fields})
assert all(sum(s.get(k,0) for k in ['invalid_url','reuse_existing','new_scan_required','reuse_scheduled_url'])==1204 for s in summary.values())
output=dict(targets=1204,match_rule='Exact submitted URL after scheme/host case, default port and empty root-slash normalization; fragment removed; paths/queries retained; failures are reused, not automatically retried',tools=summary)
(OUT/'summary.json').write_text(json.dumps(output,indent=2));print(json.dumps(output,indent=2))

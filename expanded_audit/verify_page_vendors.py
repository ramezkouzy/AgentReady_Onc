"""Independent file/URL/denominator reconciliation; makes no network requests."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,quote
BASE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--partial',action='store_true');args=ap.parse_args()
OUT=BASE.parent/'outputs/page_vendor_results'
CF=BASE/'runs/cloudflare_pages_delta_v6';LH=BASE/'runs/lighthouse_pages_delta_v1'
def load(p):
    p=Path(p);b=p.read_bytes()
    return json.loads(gzip.decompress(b) if p.suffix=='.gz' else b)
def read(name):
    with (OUT/name).open(newline='') as f:return list(csv.DictReader(f))
def key(url):
    p=urlsplit(url);host=(p.hostname or '').lower().encode('idna').decode();port=p.port
    return urlunsplit((p.scheme.lower(),host+(':'+str(port) if port and (p.scheme.lower(),port) not in [('https',443),('http',80)] else ''),quote(p.path or '/',safe="/:@-._~!$&'()*+,;=%"),p.query,''))
frame=load(BASE/'runs/pages_full_v2/frame.json');byid={p['page_id']:p for p in frame}
metrics=read('page_vendor_metrics.csv');byrow={r['page_id']:r for r in metrics}
assert len(metrics)==len(byrow)==1204 and byrow.keys()==byid.keys()
summary=load(OUT/'summary.json');raw_hashes=0;collected_archive_refs=0;acknowledged_agents=0;reused=0;aliases=0;new_requests={}
for tool,run in [('cloudflare',CF),('lighthouse',LH)]:
    plan=load(CF/'reuse_plan'/f'{tool}_plan.json');plans={r['page_id']:r for r in plan}
    queue=load(run/'frame.json');queue_keys=[key(p['target_url']) for p in queue]
    manifest=load(run/'manifest.json')
    assert hashlib.sha256((run/'frame.json').read_bytes()).hexdigest()==manifest['frame_sha256']
    names=['cloudflare.mjs','target.mjs'] if tool=='cloudflare' else ['collect.mjs','child.mjs','package.json','package-lock.json','target.mjs']
    assert hashlib.sha256(b''.join((run/'code'/name).read_bytes() for name in names)).hexdigest()==manifest['code_sha256']
    for f in (run/'sites').glob('*.json'):
        record=load(f);assert record['fingerprint']==manifest['fingerprint']
        ref=record.get('raw_result' if tool=='cloudflare' else 'report')
        if ref:
            p=run/ref['path'];assert p.resolve().is_relative_to(run.resolve())
            content=gzip.decompress(p.read_bytes())
            assert len(content)==ref['bytes'] and hashlib.sha256(content).hexdigest()==ref['sha256']
            collected_archive_refs+=1
    assert len(queue_keys)==len(set(queue_keys)),'Repeated normalized request in '+tool+' queue'
    assert {p['page_id'] for p in queue}=={p['page_id'] for p in plan if p['action']=='new_scan_required'}
    existing_keys={p['normalized_request_key'] for p in plan if p['action']=='reuse_existing'}
    assert not existing_keys.intersection(queue_keys),'Previously scanned URL was queued again'
    if tool=='cloudflare':
        accepted=[load(f) for f in (run/'submissions').glob('p-*.json')]
        accepted_keys=[key(r['submitted_url']) for r in accepted]
        assert len(accepted_keys)==len(set(accepted_keys))
        assert len({r['uuid'] for r in accepted})==len(accepted)
        assert set(accepted_keys)<=set(queue_keys) and not set(accepted_keys).intersection(existing_keys)
        for r in accepted:
            agent=((r.get('submission_response') or {}).get('options') or {}).get('useragent')
            if agent is not None:
                assert agent==manifest['protocol']['customagent'];acknowledged_agents+=1
    new_requests[tool]=len(queue_keys)
    for p in plan:
        r=byrow[p['page_id']];state=r[tool+'.state'];kind=r[tool+'.source_kind']
        assert key(r['target_url'])==p['normalized_request_key'] if p['action']!='invalid_url' else True
        if p['action']=='reuse_existing':
            assert kind==p['source']['source_kind'];assert key(p['source']['submitted_url'])==key(r['target_url']);reused+=1
        elif p['action']=='reuse_scheduled_url':
            canonical=p['source']['source_page_id'];assert plans[canonical]['action']=='new_scan_required'
            assert key(byrow[canonical]['target_url'])==key(r['target_url'])
            assert kind in ['shared_exact_url_delta','pending'];aliases+=1
            if kind!='pending':
                for suffix in ['state','observation_time','scan_uuid' if tool=='cloudflare' else 'report_sha256']:
                    assert r.get(tool+'.'+suffix)==byrow[canonical].get(tool+'.'+suffix)
        elif p['action']=='invalid_url':assert state==kind=='invalid_url'
        else:assert kind in ['new_delta_scan','pending']
        if not args.partial:assert state!='pending'
        if state!='measured':
            scores=['accessibility_score','agentic_category_score','single_run_cls'] if tool=='lighthouse' else ['content_site_seven_check_score']
            assert all(not r.get(tool+'.'+s) for s in scores),(p['page_id'],tool,'failed observation carries score')
        suffix='report' if tool=='lighthouse' else 'raw_result'
        file=r.get(tool+'.'+suffix+'_file');expected=r.get(tool+'.'+suffix+'_sha256')
        if file:
            b=Path(file).read_bytes();b=gzip.decompress(b) if file.endswith('.gz') else b
            assert hashlib.sha256(b).hexdigest()==expected;raw= json.loads(b);raw_hashes+=1
            submitted=raw.get('requestedUrl') if tool=='lighthouse' else raw.get('task',{}).get('url')
            if submitted:assert key(submitted)==key(r['target_url']),(tool,p['page_id'],'source request mismatch')
            if tool=='cloudflare':
                assert raw.get('task',{}).get('uuid')==r['cloudflare.scan_uuid']
                if r.get('cloudflare.report_url'):assert raw['task']['reportURL']==r['cloudflare.report_url']
    assert dict(Counter(r[tool+'.state'] for r in metrics))==summary[tool]['states']
    assert dict(Counter(r[tool+'.source_kind'] for r in metrics))==summary[tool]['source_kinds']
    assert sum(summary[tool]['states'].values())==1204
for r in read('vendor_source_provenance.csv'):
    assert hashlib.sha256(Path(r['source_file']).read_bytes()).hexdigest()==r['source_sha256']
audits=read('lighthouse_audits_long.csv');checks=read('cloudflare_checks_long.csv')
assert len(audits)==summary['lighthouse']['retained_audit_rows']
assert len(checks)==summary['cloudflare']['retained_check_rows']
assert len({(r['page_id'],r['audit_id']) for r in audits})==len(audits)
assert len({(r['page_id'],r['check_id']) for r in checks})==len(checks)
for r in audits:
    if r['applicable_measured_observation']=='True':
        assert r['source_state']=='measured' and r['score']!=''
        assert r['score_display_mode'] not in ['notApplicable','informative','manual','error']
        assert (r['passed_ge_0_9']=='True')==(float(r['score'])>=.9)
    else:assert not r['passed_ge_0_9']
origin_checks=read('cloudflare_origin_observations.csv');page_checks=read('cloudflare_page_checks.csv')
assert len(origin_checks)+len(page_checks)==len(checks)
assert all(r['scope']=='origin_or_domain' for r in origin_checks)
assert all(r['scope']!='origin_or_domain' for r in page_checks)
latest=read('cloudflare_origin_latest.csv');assert len({(r['effective_origin'],r['check_id']) for r in latest})==len(latest)
groups=defaultdict(list)
for r in origin_checks:
    if r['effective_origin']:groups[(r['effective_origin'],r['check_id'])].append(r)
for r in latest:
    members=groups[(r['effective_origin'],r['check_id'])]
    expected=max(members,key=lambda x:(x['observation_time'],x['scan_uuid']))
    assert (r['observation_time'],r['scan_uuid'],r['status'])==(expected['observation_time'],expected['scan_uuid'],expected['status'])
    assert int(r['observations_n'])==len({x['scan_uuid'] for x in members})
    assert int(r['listed_target_links_n'])==len(members)
dictionary={r['field'] for r in read('vendor_data_dictionary.csv')};assert dictionary==set(metrics[0])
secrets=load(BASE/'config/cloudflare_credentials.json')
for f in OUT.iterdir():
    if f.suffix not in ['.csv','.json','.html','.py']:continue
    b=f.read_bytes();assert secrets['api_token'].encode() not in b and secrets['account_id'].encode() not in b
verification=dict(full_run_complete=not any(r[t+'.state']=='pending' for r in metrics for t in ['lighthouse','cloudflare']),listed_targets=1204,
    unique_new_request_targets=new_requests,reused_source_links_checked=reused,shared_normalized_url_links_checked=aliases,
    raw_report_hashes_checked=raw_hashes,lighthouse_audit_rows=len(audits),cloudflare_check_rows=len(checks),
    collected_archive_refs_checked=collected_archive_refs,frozen_tool_code_hashes_verified=True,run_frame_hashes_verified=True,
    creation_user_agent_acknowledgments_checked=acknowledged_agents,
    exact_submitted_urls_reconciled=True,existing_urls_excluded_from_new_queues=True,failed_scores_suppressed=True,
    origin_checks_separated=True,latest_origin_selection_verified=True,source_file_hashes_verified=True,credentials_absent_from_exports=True)
(OUT/'verification.json').write_text(json.dumps(verification,indent=2));print(json.dumps(verification,indent=2))

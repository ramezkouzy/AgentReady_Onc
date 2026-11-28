"""Independently verify listed-page coverage, archives and separated joins."""
import csv
import gzip
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,quote
RUN=Path(sys.argv[1]).resolve()
partial='--partial' in sys.argv
def load(p):return json.loads(p.read_text())
def read(name):
    with (RUN/name).open(newline='') as f:return list(csv.DictReader(f))
frame=load(RUN/'frame.json');manifest=load(RUN/'manifest.json');summary=load(RUN/'summary.json')
assert len(frame)==len({p['listed_url'] for p in frame})==len({p['page_id'] for p in frame})==1204
assert hashlib.sha256((RUN/'frame.json').read_bytes()).hexdigest()==manifest['frame_sha256']
files={p.stem:p for p in (RUN/'sites').glob('*.json')}
expected_ids={p['page_id'] for p in frame}
assert set(files)<=expected_ids
if not partial:assert set(files)==expected_ids,'Incomplete listed-URL collection'
archives=coverages=invalid=path_checked=0
for target in frame:
    if target['page_id'] not in files:continue
    r=load(files[target['page_id']]);assert r['fingerprint']==manifest['fingerprint']
    assert 'collector_error' not in r,(target['page_id'],r.get('collector_error'))
    assert r['listed_url']==target['listed_url'] and r['target_url']==target['target_url']
    assert r['duration_ms']>=0 and r['started_utc']<=r['finished_utc']
    if target['url_eligible']:
        a=urlsplit(target['target_url']);b=urlsplit(r['requested_url'])
        expected_path=quote(a.path or '/',safe="/:@-._~!$&'()*+,;=%")
        assert (a.scheme,a.hostname,expected_path,a.query,a.fragment)==(b.scheme,b.hostname,b.path or '/',b.query,b.fragment),(target['listed_url'],'path altered')
        path_checked+=1
    else:
        assert r['http']['state']==r['browser']['state']=='invalid_url'
        assert not r['metrics'] and not r['http'].get('chain') and not r['browser'].get('chain')
        invalid+=1
    analyses={}
    for client in ['http','browser']:
        obs=r[client];assert obs.get('state')
        if obs['state']!='measured':
            prefixes=('http_',) if client=='http' else ('initial_','rendered_')
            assert not any(k.startswith(prefixes) for k in r['metrics']),(target['page_id'],'failed observation has features')
        for value in obs.values():
            if not isinstance(value,dict) or not {'path','sha256','bytes'}<=value.keys():continue
            p=RUN/value['path'];assert p.resolve().is_relative_to(RUN)
            body=gzip.decompress(p.read_bytes());assert len(body)==value['bytes']
            assert hashlib.sha256(body).hexdigest()==value['sha256']
            archives+=1
            if value['path'].endswith('.analysis.json.gz'):
                for label in ['http','initial','rendered']:
                    if obs.get(label+'_evidence')==value:analyses[label]=json.loads(body)
    for label,key in [('initial','initial_html_token_coverage'),('http','http_to_rendered_token_coverage')]:
        value=r['metrics'].get(key)
        if value is None:continue
        a=Counter(re.findall(r'[^\W_]+',analyses[label]['main_text'].lower()))
        b=Counter(re.findall(r'[^\W_]+',analyses['rendered']['main_text'].lower()))
        assert sum(b.values())>=50
        expected=sum(min(a[t],n) for t,n in b.items())/sum(b.values())
        assert 0<=value<=1 and abs(value-expected)<1e-9,(target['page_id'],key)
        coverages+=1
    value=r['metrics'].get('initial_html_link_coverage')
    if value is not None:
        a={x['url'] for x in analyses['initial']['evidence']['links'] if x['url']}
        b={x['url'] for x in analyses['rendered']['evidence']['links'] if x['url']}
        assert b and abs(value-len(a&b)/len(b))<1e-9
        coverages+=1
if not partial:assert invalid==6 and path_checked==1198
assert invalid+path_checked==len(files)
pages=read('page_metrics.csv');links=read('program_links.csv');policy=read('origin_policy.csv');homes=read('homepage_reference.csv')
assert len(pages)==1204 and len(links)==1374 and len(policy)==len(homes)==690
assert all(p['page.scan_state']==('completed' if p['page_id'] in files else 'not_attempted') for p in pages)
assert not any(k.startswith('existing.') or k.startswith('new.') or k.startswith('origin_policy.') for k in pages[0]),'Mixed measurement levels in page table'
page_ids={p['page_id'] for p in pages};domain_ids={p['domain_origin_id'] for p in policy}
assert all(not h['page_id'] or h['page_id'] in page_ids for h in links)
assert all(not h['domain_origin_id'] or h['domain_origin_id'] in domain_ids for h in links)
assert sum(not h['page_id'] for h in links)==7
assert sum(not h['domain_origin_id'] for h in links)==13
assert Counter(h['page_id'] for h in links if h['page_id'])==Counter({p['page_id']:int(p['n_program_records']) for p in pages})
assert summary['completed']==len(files) and summary['unattempted']==1204-len(files)
assert summary['targets_with_path_or_query']==357
source_spec=load(RUN/'source_manifest.json');source=Path(source_spec['source_directory'])
for name,sha in source_spec['source_sha256'].items():assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha
assert hashlib.sha256((RUN/'homepage_reference.csv').read_bytes()).hexdigest()==summary['homepage_reference_sha256']
for name,sha in summary['processing_sha256'].items():assert hashlib.sha256((RUN/'code'/name).read_bytes()).hexdigest()==sha
code=''.join((RUN/'code'/name).read_text() for name in ['collect.mjs','extract.mjs','target.mjs'])
assert hashlib.sha256(code.encode()).hexdigest()==manifest['code_sha256']
dictionary={r['field'] for r in read('page_data_dictionary.csv')}
assert dictionary==set(pages[0]),'Incomplete page dictionary'
result=dict(verified_listed_targets=len(files),full_run_complete=len(files)==1204,verified_program_links=1374,verified_origin_policy_rows=690,
    verified_homepage_reference_rows=690,path_and_query_preservation_checked=path_checked,invalid_targets_retained_without_requests=invalid,
    verified_compressed_archives=archives,independently_recomputed_coverage_values=coverages,
    original_source_files_unchanged=True,homepage_reference_unchanged=True,measurement_levels_separated=True,
    verification_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
shutil.copyfile(Path(__file__),RUN/'code/verify_pages.py')
(RUN/('verification_partial.json' if partial else 'verification.json')).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

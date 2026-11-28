"""Independent mechanical integrity checks for the frozen full run."""
import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path
from collections import Counter

BASE=Path(__file__).resolve().parent
RUN=Path(sys.argv[1]).resolve()
frame=json.loads((RUN/'frame.json').read_text())
manifest=json.loads((RUN/'manifest.json').read_text())
files=list((RUN/'sites').glob('*.json'))
expected={r['origin_id'] for r in frame}
assert len(frame)==len(expected)==690
assert {f.stem for f in files}==expected,'Run is incomplete or has unexpected IDs'
raw_archives=0
coverage_checks=0
for file in files:
    r=json.loads(file.read_text())
    assert r['fingerprint']==manifest['fingerprint']
    assert r['started_utc']<=r['finished_utc']
    assert r['duration_ms']>=0
    assert 'collector_error' not in r,(file.name,r.get('collector_error'))
    m=r['metrics']
    evidence={}
    for profile in ['http','browser']:
        obs=r[profile]
        assert obs.get('state'),(file.name,profile)
        if obs['state']!='measured':
            prefixes=['http_'] if profile=='http' else ['initial_','rendered_']
            assert not any(k.startswith(tuple(prefixes)) for k in m),(file.name,'failed-page features')
        for value in obs.values():
            if not isinstance(value,dict) or not {'path','sha256','bytes'}.issubset(value):continue
            p=RUN/value['path'];assert p.resolve().is_relative_to(RUN)
            body=gzip.decompress(p.read_bytes())
            assert hashlib.sha256(body).hexdigest()==value['sha256'],p
            assert len(body)==value['bytes'],p
            if value['path'].endswith('.analysis.json.gz'):evidence[value['path']]=json.loads(body)
            raw_archives+=1
    for key in ['initial_html_token_coverage','http_to_rendered_token_coverage','initial_html_link_coverage']:
        if m.get(key) is not None:assert 0<=m[key]<=1,(file.name,key)
    for profile in ['http','initial','rendered']:
        prefix=profile+'_'
        if prefix+'jsonld_block_count' in m:
            assert m[prefix+'jsonld_block_count']==m[prefix+'jsonld_parseable_count']+m[prefix+'jsonld_invalid_count']
        if prefix+'canonical_count' in m:
            assert m[prefix+'canonical_valid_http_count']<=m[prefix+'canonical_count']
    def analysis(label):
        profile='http' if label=='http' else 'browser'
        ref=r[profile].get(label+'_evidence')
        return evidence.get(ref['path']) if ref else None
    target=analysis('rendered')
    for label,key in [('initial','initial_html_token_coverage'),('http','http_to_rendered_token_coverage')]:
        value=m.get(key)
        if value is None:continue
        source=analysis(label)
        assert source is not None and target is not None
        a=Counter(re.findall(r'[^\W_]+',source['main_text'].lower()))
        b=Counter(re.findall(r'[^\W_]+',target['main_text'].lower()))
        total=sum(b.values());assert total>=50
        computed=sum(min(a[t],n) for t,n in b.items())/total
        assert abs(value-computed)<1e-9,(file.name,key,value,computed)
        coverage_checks+=1
    if m.get('initial_html_link_coverage') is not None:
        source=analysis('initial')
        a={x['url'] for x in source['evidence']['links'] if x['url']}
        b={x['url'] for x in target['evidence']['links'] if x['url']}
        assert b and abs(m['initial_html_link_coverage']-len(a&b)/len(b))<1e-9
        coverage_checks+=1

with (RUN/'website_metrics.csv').open(newline='') as f:website=list(csv.DictReader(f))
with (RUN/'hospital_metrics.csv').open(newline='') as f:hospital=list(csv.DictReader(f))
assert len(website)==690 and len(hospital)==1374
assert len({r['origin_id'] for r in website})==690
assert len({r['hospital_id'] for r in hospital})==1374
assert sum(r['new.scan_state']=='no_mapped_website' for r in hospital)==13
assert all(r['new.scan_state']=='completed' for r in website)
summary=json.loads((RUN/'summary.json').read_text())
assert summary['completed_origins']==690 and summary['unattempted_origins']==0
for row in summary['headline_components']:
    assert 0<=row['n']<=row['denominator']<=690
for name,digest in summary['processing_sha256'].items():
    assert hashlib.sha256((RUN/'code'/name).read_bytes()).hexdigest()==digest
collection_code=(RUN/'code/collect.mjs').read_bytes().decode()+(RUN/'code/extract.mjs').read_bytes().decode()
assert hashlib.sha256(collection_code.encode()).hexdigest()==manifest['code_sha256']
result={'verified_site_records':690,'verified_hospital_records':1374,'verified_compressed_archives':raw_archives,'checks':'IDs, complete frame, observation states, failure/missingness separation, archive hashes and lengths, metric bounds, metadata count identities, code hashes and cohort joins'}
result['independently_recomputed_coverage_values']=coverage_checks
result['verification_code_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
source_spec=json.loads((BASE/'config/source_manifest.json').read_text())
source=Path(source_spec['source_directory'])
provided=json.loads((source/'manifest.json').read_text())
for name,digest in source_spec['sha256'].items():
    actual=hashlib.sha256((source/name).read_bytes()).hexdigest()
    assert actual==digest,(name,'source changed')
    if name in provided['files']:assert actual==provided['files'][name]['sha256'],(name,'provided manifest mismatch')
result['original_source_files_unchanged']=list(source_spec['sha256'])
(RUN/'verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))

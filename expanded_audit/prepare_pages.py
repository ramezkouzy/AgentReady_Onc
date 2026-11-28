"""Freeze all distinct supplied listed URLs without dropping paths or failures."""
import csv
import hashlib
import json
from collections import defaultdict,Counter
from pathlib import Path
from urllib.parse import urlsplit
BASE=Path(__file__).resolve().parent
SOURCE=Path(json.loads((BASE/'config/source_manifest.json').read_text())['source_directory'])
OUT=BASE/'config/pages'
OUT.mkdir(parents=True,exist_ok=True)
def read(name):
    with (SOURCE/name).open(newline='') as f:return list(csv.DictReader(f))
hospitals=read('hospitals.csv');web={r['origin_id']:r for r in read('websites.csv')}
groups=defaultdict(list)
for h in hospitals:
    if h['listed_url'].strip():groups[h['listed_url'].strip()].append(h)
frame=[];links=[];normalizations=Counter()
for listed,hs in sorted(groups.items()):
    # Exact listed strings define targets; different fragments/schemes remain
    # separate targets even if a browser later converges them on one document.
    requested=listed if '://' in listed else 'https://'+listed
    p=urlsplit(requested)
    eligible=p.scheme in ['http','https'] and bool(p.hostname) and not p.username and not p.password and not any(c.isspace() for c in p.netloc)
    issue='' if eligible else 'missing_or_invalid_hostname_or_embedded_credentials'
    normalization='none' if requested==listed else 'prepend_https'
    normalizations[normalization]+=1
    pid='p-'+hashlib.sha256(listed.encode()).hexdigest()[:16]
    origins=sorted({h['origin_id'] for h in hs if h['origin_id']})
    domains=sorted({web[o]['site_id'] for o in origins})
    frame.append(dict(page_id=pid,listed_url=listed,target_url=requested,url_normalization=normalization,
        url_eligible=eligible,url_issue=issue,requested_host=(p.hostname or '').lower(),listed_has_path_or_query=p.path not in ['','/'] or bool(p.query),
        n_program_records=len(hs),hospital_ids=sorted(h['hospital_id'] for h in hs),
        domain_origin_ids=origins,domain_site_ids=domains,tiers=sorted({h['tier'] for h in hs})))
by_url={p['listed_url']:p for p in frame}
for h in hospitals:
    p=by_url.get(h['listed_url'].strip())
    links.append(dict(hospital_id=h['hospital_id'],name=h['name'],city=h['city'],state=h['state'],tier=h['tier'],
        listed_url=h['listed_url'],page_id=p['page_id'] if p else '',domain_origin_id=h['origin_id'],
        mapped_homepage=h['website'],cluster_id=h['cluster_id'],ccn=h['ccn'],rural=h['rural'],
        safety_net=h['safety_net'],beds=h['beds'],ownership=h['ownership'],descriptive_only=h['descriptive_only']))
# Hash order distributes shared systems through the run rather than querying
# each system's entire group in a burst. Collection also serializes shared keys.
frame.sort(key=lambda r:r['page_id'])
assert len(frame)==1204 and len({p['page_id'] for p in frame})==1204
assert len(links)==1374 and sum(bool(h['page_id']) for h in links)==1367
assert sum(p['n_program_records'] for p in frame)==1367
assert sum(not p['domain_origin_ids'] for p in frame)==6
(OUT/'frame.json').write_text(json.dumps(frame,indent=2))
(OUT/'program_links.json').write_text(json.dumps(links,indent=2))
protocol=json.loads((BASE/'config/protocol.json').read_text())
protocol.update(version='1.1.1',unit='One directed retrieval per exact distinct listed URL and client; paths, queries and fragments retained',
    concurrency=8,between_target_gap_ms=2000,rate_policy='Eight targets globally; serialize requested hostname and corrected mapped registrable domain; minimum two-second gap between targets and two seconds between clients',
    identification='Both clients append AgentReadyOncologyResearch/1.1.1 to the same Chromium User-Agent; no vendor bot impersonation')
protocol['scope_exclusions']=[x for x in protocol['scope_exclusions'] if x!='interior-page crawl']
protocol['scope_exclusions']+=['link-following crawl beyond supplied URLs','automated replacement of stale listed URLs','assumption that each listed URL is a verified cancer-program landing page']
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
# Pilot spans a non-root path/query, a repeated URL, a reviewed stale mapping,
# an unmapped listed URL, a VA override and a root URL. Twelve unique targets.
pilot=[]
for predicate in [lambda p:p['listed_has_path_or_query'],lambda p:p['n_program_records']>1,
    lambda p:not p['domain_origin_ids'],lambda p:p['url_eligible']==False,lambda p:any('va.gov'==d for d in p['domain_site_ids']),
    lambda p:any('confirmed_by_hand'==h['resolution_status'] for h in groups[p['listed_url']]),
    lambda p:not p['listed_has_path_or_query']]:
    choices=[p for p in frame if p['page_id'] not in pilot and predicate(p)]
    pilot.extend(p['page_id'] for p in choices[:2])
(OUT/'pilot_ids.json').write_text(json.dumps(pilot,indent=2))
manifest=dict(source_directory=str(SOURCE),source_sha256={name:hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in ['hospitals.csv','websites.csv']},
    unique_listed_url_targets=len(frame),program_records=len(links),records_with_listed_url=1367,
    records_without_listed_url=7,listed_targets_without_corrected_domain_mapping=6,
    targets_with_path_or_query=sum(p['listed_has_path_or_query'] for p in frame),eligible_url_targets=sum(p['url_eligible'] for p in frame),invalid_url_targets=sum(not p['url_eligible'] for p in frame),normalizations=dict(normalizations),
    homepage_run=str(BASE/'runs/full_v1'),pilot_targets=len(pilot))
(OUT/'source_manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))

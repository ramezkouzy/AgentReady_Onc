"""Explain supplied mapping reductions; no URL resolution or identity validation."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent.parent
SOURCE=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_data')
OUT=ROOT/'outputs/denominator_breakdown'
OUT.mkdir(parents=True,exist_ok=True)
def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
old=read(SOURCE/'study_dataset/hospitals.csv')
new=read(SOURCE/'corrected_dataset/hospitals.csv')
old_by={r['hospital_id']:r for r in old}
web={r['origin_id']:r for r in read(SOURCE/'corrected_dataset/websites.csv')}
def host(u):
    u=u.strip()
    if not u:return ''
    return (urlsplit(u if '://' in u else 'https://'+u).hostname or '').lower()
def pathful(u):
    if not u.strip():return False
    p=urlsplit(u if '://' in u else 'https://'+u)
    return p.path not in ['','/'] or bool(p.query)
groups=defaultdict(list)
for h in new:
    if h['origin_id']:groups[h['origin_id']].append(h)
assert len(groups)==690
ccns=Counter(h['ccn'] for h in new if h['ccn'])
origin_rows=[]
for oid,hs in groups.items():
    urls={h['listed_url'].strip() for h in hs if h['listed_url'].strip()}
    hosts={host(u) for u in urls}
    prev={old_by[h['hospital_id']]['origin_id'] for h in hs if old_by[h['hospital_id']]['origin_id']}
    c=Counter(h['ccn'] for h in hs if h['ccn'])
    origin_rows.append(dict(origin_id=oid,mapped_origin=web[oid]['website'],program_records=len(hs),
        records_beyond_first=len(hs)-1,unique_listed_urls=len(urls),unique_listed_hosts=len(hosts),
        path_or_query_listed_urls=sum(pathful(u) for u in urls),
        records_with_changed_origin=sum(old_by[h['hospital_id']]['origin_id']!=oid for h in hs),
        unique_previous_origins=len(prev),states='; '.join(sorted({h['state'] for h in hs})),
        tiers='; '.join(sorted({h['tier'] for h in hs})),
        records_with_ccn=sum(c.values()),distinct_nonempty_ccns=len(c),
        records_beyond_first_with_repeated_ccn=sum(n-1 for n in c.values()),
        program_names='; '.join(h['name'] for h in hs)))
origin_rows.sort(key=lambda r:(-r['program_records'],r['mapped_origin']))
members=[]
for h in new:
    before=old_by[h['hospital_id']]
    members.append(dict(mapped_origin=h['website'],origin_group_size=len(groups[h['origin_id']]) if h['origin_id'] else 0,
        hospital_id=h['hospital_id'],name=h['name'],city=h['city'],state=h['state'],tier=h['tier'],
        source=h['source'],coc_category=h['coc_category'],listed_url=h['listed_url'],
        listed_url_has_path_or_query=pathful(h['listed_url']),listed_host=host(h['listed_url']),
        previous_mapped_origin=before['website'],origin_changed=before['origin_id']!=h['origin_id'],
        resolution_status=h['resolution_status'],fix_rule=h['fix_rule'],
        ccn=h['ccn'],same_ccn_record_count=ccns.get(h['ccn'],0) if h['ccn'] else None,
        origin_id=h['origin_id'],previous_origin_id=before['origin_id']))
members.sort(key=lambda r:(-r['origin_group_size'],r['mapped_origin'],r['name']))
mapped=[h for h in new if h['origin_id']]
shared=[r for r in origin_rows if r['program_records']>1]
changed=[h for h in new if h['origin_id']!=old_by[h['hospital_id']]['origin_id']]
old_ids={h['origin_id'] for h in old if h['origin_id']}
new_ids=set(groups)
size_counts=Counter(len(v) for v in groups.values())
distribution=[]
for lo,hi,label in [(1,1,'1'),(2,2,'2'),(3,5,'3–5'),(6,10,'6–10'),(11,10000,'11+')]:
    sizes=[n for n in size_counts for _ in range(size_counts[n]) if lo<=n<=hi]
    distribution.append(dict(records_per_origin=label,origins=len(sizes),program_records=sum(sizes),records_beyond_first=sum(n-1 for n in sizes)))
summary=dict(hospital_program_records=len(new),records_without_origin=len(new)-len(mapped),mapped_program_records=len(mapped),
    unique_listed_urls_among_mapped_records=len({h['listed_url'].strip() for h in mapped}),
    exact_listed_url_repetitions_among_mapped_records=len(mapped)-len({h['listed_url'].strip() for h in mapped}),
    distinct_listed_urls_consolidated_beyond_origin_count=len({h['listed_url'].strip() for h in mapped})-len(groups),
    unique_listed_urls=len({h['listed_url'].strip() for h in new if h['listed_url'].strip()}),
    unique_mapped_origins=len(groups),single_record_origins=sum(n==1 for n in [len(v) for v in groups.values()]),
    multiple_record_origins=len(shared),program_records_in_multiple_record_origins=sum(r['program_records'] for r in shared),
    records_beyond_first=sum(r['records_beyond_first'] for r in shared),
    shared_groups_multiple_listed_urls=sum(r['unique_listed_urls']>1 for r in shared),
    shared_groups_single_listed_url=sum(r['unique_listed_urls']==1 for r in shared),
    shared_groups_no_listed_url=sum(r['unique_listed_urls']==0 for r in shared),
    shared_groups_multiple_listed_hosts=sum(r['unique_listed_hosts']>1 for r in shared),
    shared_groups_any_path_or_query=sum(r['path_or_query_listed_urls']>0 for r in shared),
    original_origins=len(old_ids),removed_origins=len(old_ids-new_ids),added_origins=len(new_ids-old_ids),
    records_with_changed_origin=len(changed),
    changed_records_former_origins=len({old_by[h['hospital_id']]['origin_id'] for h in changed}),
    changed_records_destination_origins=len({h['origin_id'] for h in changed}),
    repeated_ccn_groups=sum(n>1 for n in ccns.values()),records_with_repeated_ccn=sum(n for n in ccns.values() if n>1),
    records_with_ccn=sum(ccns.values()),distinct_nonempty_ccns=len(ccns),
    distribution=distribution,top_origins=origin_rows[:20],
    note='Counts reproduce supplied mappings, not an independent validation of shared infrastructure, hospital identity, or URL redirects.')
assert summary['single_record_origins']+summary['multiple_record_origins']==690
assert summary['single_record_origins']+summary['program_records_in_multiple_record_origins']==1361
assert summary['records_beyond_first']==1361-690
assert summary['original_origins']-summary['removed_origins']+summary['added_origins']==690
assert len({h['hospital_id'] for h in new})==1374
for name,data in [('summary',summary),('origins',origin_rows),('members',members)]:
    (OUT/(name+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False))
for name,rows in [('origin_groups',origin_rows),('program_mapping',members),('address_changes',[r for r in members if r['origin_changed']])]:
    with (OUT/(name+'.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
sources={str(SOURCE/p):hashlib.sha256((SOURCE/p).read_bytes()).hexdigest() for p in ['study_dataset/hospitals.csv','corrected_dataset/hospitals.csv','corrected_dataset/websites.csv']}
(OUT/'sources.json').write_text(json.dumps(sources,indent=2))
print(json.dumps({k:v for k,v in summary.items() if k!='top_origins'},indent=2))
print(json.dumps(summary['top_origins'],indent=2))

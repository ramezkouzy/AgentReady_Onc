"""Separate listed-page measurements, origin policies and homepage references."""
import argparse
import csv
import gzip
import hashlib
import html
import json
import shutil
import statistics
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from metadata import extract_metadata,VERSION as METADATA_VERSION

BASE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('run');ap.add_argument('--partial',action='store_true');args=ap.parse_args()
RUN=Path(args.run).resolve()
def load(p):return json.loads(p.read_text())
def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def save(name,rows,fields=None):
    if fields is None:fields=list(dict.fromkeys(k for row in rows for k in row))
    with (RUN/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
frame=load(RUN/'frame.json');manifest=load(RUN/'manifest.json')
source_manifest=load(RUN/'source_manifest.json') if (RUN/'source_manifest.json').exists() else load(BASE/'config/pages/source_manifest.json')
SOURCE=Path(source_manifest['source_directory'])
links=load(RUN/'program_links.json') if (RUN/'program_links.json').exists() else load(BASE/'config/pages/program_links.json')
records={}
for f in sorted((RUN/'sites').glob('*.json')):
    r=load(f);assert r['fingerprint']==manifest['fingerprint'];records[r['page_id']]=r
assert set(records)<=set(p['page_id'] for p in frame)
if not args.partial:assert len(records)==len(frame)==1204,'Incomplete listed-URL run'
rows=[]
for target in frame:
    r=records.get(target['page_id'])
    row={k:target[k] for k in ['page_id','listed_url','target_url','url_normalization','url_eligible','url_issue','requested_host','listed_has_path_or_query','n_program_records','hospital_ids','domain_origin_ids','domain_site_ids','tiers']}
    row['page.scan_state']='completed' if r else 'not_attempted'
    for k in ['requested_url','started_utc','finished_utc','duration_ms','warnings','collector_error']:row['page.'+k]=(r or {}).get(k)
    for client in ['http','browser']:
        obs=(r or {}).get(client,{})
        for k in ['state','status','url','duration_ms','error','navigation_error','challenge_encountered','challenge_resolved']:
            if (client=='http' and k in ['navigation_error','challenge_encountered','challenge_resolved']) or (client=='browser' and k=='error'):continue
            row[f'page.{client}.{k}']=obs.get(k)
        for header in ['last-modified','x-robots-tag']:
            val=(obs.get('headers') or {}).get(header)
            name=header.replace('-','_')
            row[f'page.{client}.{name}']=val
            row[f'page.{client}.{name}_present']=bool(val) if obs.get('state')=='measured' else None
        url=obs.get('url') or ''
        u=urlsplit(url);usable=u.scheme in ['http','https'] and u.hostname
        row[f'page.{client}.final_host_changed']=u.hostname.lower()!=target['requested_host'] if usable else None
        row[f'page.{client}.final_host_outside_mapped_domains']=all(u.hostname!=d and not u.hostname.endswith('.'+d) for d in target['domain_site_ids']) if usable and target['domain_site_ids'] else None
        row[f'page.{client}.final_document_key']=urlunsplit((u.scheme,u.netloc,u.path,u.query,'')) if usable else None
        req=urlsplit(target['target_url'])
        row[f'page.{client}.nonroot_request_ended_at_root']=(req.path not in ['','/'] and u.path in ['','/']) if obs.get('state')=='measured' and usable else None
    for k,v in ((r or {}).get('metrics') or {}).items():row['page.'+k]=v
    # Use the identical versioned offline metadata parser on every archived page.
    for client,label,key in [('http','http','archive'),('browser','initial','initial_archive'),('browser','rendered','rendered_archive')]:
        obs=(r or {}).get(client,{})
        ref=obs.get(key)
        if obs.get('state')!='measured' or not ref:continue
        body=gzip.decompress((RUN/ref['path']).read_bytes())
        encoding='utf-8' if label=='rendered' else obs.get('encoding','utf-8')
        try:document=body.decode(encoding,errors='replace')
        except LookupError:document=body.decode('utf-8',errors='replace')
        metadata=extract_metadata(document)
        for k,v in metadata.items():
            if k!='evidence':row['page.'+label+'_'+k]=v
        (RUN/'derived_metadata').mkdir(exist_ok=True)
        (RUN/'derived_metadata'/f"{target['page_id']}.{label}.json").write_text(json.dumps(metadata,indent=2))
    for profile in ['initial','rendered']:
        denominator=row.get(f'page.{profile}_http_anchor_count')
        for measure in ['unnamed','generic_named']:
            n=row.get(f'page.{profile}_{measure}_http_anchor_count')
            row[f'page.{profile}_{measure}_http_anchor_fraction']=n/denominator if denominator and n is not None else None
        row[f'page.{profile}_language_present']=bool(row.get(f'page.{profile}_language')) if row.get(f'page.{profile}_main_tokens') is not None else None
    rows.append(row)
save('page_metrics.csv',rows)
save('program_links.csv',links)

# Preserve origin policy and homepage results as separate relational tables.
web=read(SOURCE/'websites.csv')
used={h['domain_origin_id'] for h in links if h['domain_origin_id']}
policy_fields=['robots_source','robots_http_status','robots_determinate','robots_refuses_named_ai','robots_refuses_star_only','robots_refuses_training_only','cf_h1_robotsTxt','cf_h1_sitemap','cf_h1_robotsTxtAiRules','cf_h1_contentSignals','cf_scan_time_utc']
policies=[dict(domain_origin_id=w['origin_id'],mapped_origin=w['website'],registrable_domain=w['site_id'],scope='Historical origin-level context; not path-specific permission',**{'origin_policy.'+k:w[k] for k in policy_fields}) for w in web if w['origin_id'] in used]
assert len(policies)==690
save('origin_policy.csv',policies)
home=Path(source_manifest['homepage_run'])/'website_metrics.csv'
shutil.copyfile(home,RUN/'homepage_reference.csv')

measured=[r for r in rows if r.get('page.browser.state')=='measured']
destinations=defaultdict(list)
for r in measured:destinations[r['page.browser.final_document_key']].append(r)
collisions=[dict(final_document_key=url,listed_url_targets=len(rs),program_records=sum(r['n_program_records'] for r in rs),page_ids=[r['page_id'] for r in rs],listed_urls=[r['listed_url'] for r in rs]) for url,rs in destinations.items() if len(rs)>1]
collisions.sort(key=lambda r:(-r['listed_url_targets'],r['final_document_key']))
save('destination_convergence.csv',collisions,['final_document_key','listed_url_targets','program_records','page_ids','listed_urls'])
flagged=[r for r in rows if r.get('page.browser.final_host_outside_mapped_domains') or r.get('page.browser.nonroot_request_ended_at_root') or r.get('url_eligible')==False]
flag_fields=['page_id','listed_url','target_url','url_eligible','url_issue','page.browser.state','page.browser.url','page.browser.final_host_outside_mapped_domains','page.browser.nonroot_request_ended_at_root','page.rendered_title','domain_origin_ids']
save('target_review_flags.csv',[{k:r.get(k) for k in flag_fields} for r in flagged],flag_fields)

features=[('Any schema.org markup','rendered_schema_any_format_present',lambda v:bool(v)),
 ('Medical entity in JSON-LD','rendered_medical_schema_object_count',lambda v:v>0),
 ('Medical JSON-LD with name, telephone and address','rendered_medical_schema_name_telephone_address_count',lambda v:v>0),
 ('Invalid JSON-LD block','rendered_jsonld_invalid_count',lambda v:v>0),
 ('Syntactically valid canonical URL','rendered_canonical_valid_http_count',lambda v:v>0),
 ('Parseable machine-readable date','rendered_machine_date_iso_count',lambda v:v>0),
 ('Unnamed visible HTTP link (DOM proxy)','rendered_unnamed_http_anchor_count',lambda v:v>0),
 ('Generic visible HTTP link name','rendered_generic_named_http_anchor_count',lambda v:v>0)]
components=[]
for label,key,test in features:
    for stratum,subset in [('All listed targets',rows),('Listed path or query', [r for r in rows if r['listed_has_path_or_query']]),('Listed root URL',[r for r in rows if not r['listed_has_path_or_query']])]:
        vals=[r['page.'+key] for r in subset if r.get('page.'+key) is not None]
        n=sum(test(v) for v in vals)
        components.append(dict(stratum=stratum,measure=label,variable='page.'+key,n=n,denominator=len(vals),percent=100*n/len(vals) if vals else None))
save('page_component_summary.csv',components)
byid={r['page_id']:r for r in rows}
strata=[]
for covariate in ['tier','rural','safety_net']:
    for level in sorted({h[covariate] or 'missing' for h in links}):
        hs=[h for h in links if (h[covariate] or 'missing')==level]
        for label,key,test in features:
            pairs=[(h,byid[h['page_id']]['page.'+key]) for h in hs if h['page_id'] and byid[h['page_id']].get('page.'+key) is not None]
            vals=[v for h,v in pairs];n=sum(test(v) for v in vals)
            strata.append(dict(covariate=covariate,level=level,measure=label,program_records=len(hs),measured_program_records=len(vals),
                distinct_page_ids=len({h['page_id'] for h,v in pairs}),distinct_clusters=len({h['cluster_id'] for h,v in pairs}),
                n=n,percent=100*n/len(vals) if vals else None,unit='Program record, inheriting its exact listed-URL observation; descriptive only'))
save('program_strata.csv',strata)
coverage=[r['page.initial_html_token_coverage'] for r in rows if r.get('page.initial_html_token_coverage') is not None]
summary=dict(generated_utc=datetime.now(timezone.utc).isoformat(),unit='Distinct exact listed URL target; no pre-scan origin deduplication',
    targets=len(frame),completed=len(records),unattempted=len(frame)-len(records),
    program_records=len(links),program_records_with_listed_url=sum(bool(h['page_id']) for h in links),program_records_without_listed_url=sum(not h['page_id'] for h in links),
    linked_origin_policy_rows=len(policies),registrable_domains=len({r['registrable_domain'] for r in policies}),
    listed_targets_without_corrected_domain_mapping=sum(not p['domain_origin_ids'] for p in frame),
    targets_with_path_or_query=sum(p['listed_has_path_or_query'] for p in frame),
    http_states=dict(Counter(r.get('page.http.state') or 'not_attempted' for r in rows)),
    browser_states=dict(Counter(r.get('page.browser.state') or 'not_attempted' for r in rows)),
    browser_measured_program_records=sum(r['n_program_records'] for r in measured),
    distinct_measured_browser_final_urls=len({r['page.browser.url'] for r in measured}),
    distinct_measured_browser_document_keys=len(destinations),
    destination_groups_with_multiple_listed_targets=len(collisions),listed_targets_in_convergent_groups=sum(g['listed_url_targets'] for g in collisions),
    nonroot_targets_ending_at_root=sum(r.get('page.browser.nonroot_request_ended_at_root')==True for r in rows),
    measured_targets_final_host_outside_mapped_domains=sum(r.get('page.browser.final_host_outside_mapped_domains')==True for r in measured),
    same_navigation_text_coverage=dict(n=len(coverage),median=statistics.median(coverage) if coverage else None,below_25_percent=sum(v<.25 for v in coverage),below_75_percent=sum(v<.75 for v in coverage)),
    headline_components=[r for r in components if r['stratum']=='All listed targets'],
    source_manifest=source_manifest,homepage_reference_sha256=hashlib.sha256(home.read_bytes()).hexdigest(),
    collector_fingerprint=manifest['fingerprint'],metadata_parser_version=METADATA_VERSION,
    interpretation='Exploratory listed-URL technical audit. Listed URLs are not verified cancer landing pages. Failures do not prove AI-specific denial. Lighthouse and Cloudflare exact-URL results are exported separately, reusing historical observations and scanning missing URLs only. No patient-task outcomes, clinical validation, or new composite index.')
for name in ['summarize_pages.py','prepare_pages.py','metadata.py']:
    shutil.copyfile(BASE/name,RUN/'code'/name)
summary['processing_sha256']={name:hashlib.sha256((RUN/'code'/name).read_bytes()).hexdigest() for name in ['summarize_pages.py','prepare_pages.py','metadata.py']}
for name in ['source_manifest.json','program_links.json']:
    if not (RUN/name).exists():shutil.copyfile(BASE/'config/pages'/name,RUN/name)
(RUN/'summary.json').write_text(json.dumps(summary,indent=2))

# Define every exported page variable using the previous complete dictionary,
# overriding units and the new URL/redirect fields rather than propagating scores.
prior={r['field']:r['definition'] for r in read(Path(source_manifest['homepage_run'])/'data_dictionary.csv')}
catalogue={r['variable']:r['exact_definition'] for r in read(BASE/'measurement_catalogue.csv')}
special={'page_id':'Stable hash of the exact trimmed listed URL; distinct URL strings are not deduplicated by origin',
 'listed_url':'Original listed URL string, trimmed only at its ends','target_url':'Directed request target, preserving supplied path, query and fragment',
 'url_normalization':'Explicit normalization rule; none or prepend_https','url_eligible':'URL can be requested safely; false entries remain invalid_url records without network requests',
 'url_issue':'Syntactic or embedded-credential issue preventing a request','requested_host':'Hostname parsed from the listed target; not an identity validation',
 'listed_has_path_or_query':'Listed path differs from empty/root, or a query is present',
 'n_program_records':'Number of program records sharing this exact listed URL','hospital_ids':'Program record identifiers sharing this exact listed URL',
 'domain_origin_ids':'Separate corrected origin identifiers linked to this URL; not page measurements','domain_site_ids':'Separate mapped registrable domains used for context and throttling','tiers':'Distinct supplied tiers represented by this exact listed URL',
 'page.scan_state':'completed or not_attempted; completed includes failed and invalid target observations',
 'page.requested_url':'WHATWG URL sent to both clients, with path/query retained; malformed entries are not requested'}
definitions=[]
for key in dict.fromkeys(k for r in rows for k in r):
    tail=key.removeprefix('page.')
    definition=special.get(key) or prior.get('new.'+tail) or catalogue.get(tail)
    if definition is None:
        if tail.endswith('.final_host_changed'):definition='Final observed HTTP(S) hostname differs from requested hostname; null without a usable final URL'
        elif tail.endswith('.final_host_outside_mapped_domains'):definition='Final hostname is outside every supplied mapped registrable domain; identity-review flag, not a confirmed wrong destination'
        elif tail.endswith('.final_document_key'):definition='Observed HTTP(S) final URL with fragment removed; query retained; used only to describe destination convergence'
        elif tail.endswith('.nonroot_request_ended_at_root'):definition='A nonroot requested path ended at an empty/root path on a measured page; descriptive, not proof of lost cancer content'
        elif tail.endswith('.last_modified'):definition='Observed Last-Modified response header; not clinical freshness'
        elif tail.endswith('.last_modified_present'):definition='Nonempty Last-Modified header on a measured observation; null on failures'
        elif tail.endswith('.x_robots_tag_present'):definition='Nonempty X-Robots-Tag header on a measured observation; null on failures'
        else:raise ValueError('Undefined page column: '+key)
    definitions.append(dict(table='page_metrics.csv',field=key,definition=definition,unit='Distinct listed-URL observation or its linkage metadata'))
save('page_data_dictionary.csv',definitions)
(RUN/'workbook_inputs.json').write_text(json.dumps(dict(pages=rows,program_links=links,origin_policy=policies),ensure_ascii=False))

def table(headers,body):
    return '<table><tr>'+''.join('<th>'+html.escape(str(x))+'</th>' for x in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>' for row in body)+'</table>'
page='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Listed program-page audit</title><style>body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:0 24px;color:#24374b;line-height:1.5}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:8px;border-bottom:1px solid #dce2e8}th{background:#edf2f6}a{color:#215f96}</style><h1>Listed program-page audit</h1>'''
page+=f'<p>{len(records)} of {len(frame)} distinct listed URL targets have records. Paths and queries are preserved. The frame links to 1,367 of 1,374 program records; seven have no listed URL.</p>'
page+='<p>Listed URLs are not verified cancer-program landing pages. Stale links, unrelated destinations, redirects and malformed URLs remain visible outcomes. The all-target feature percentages below are exploratory. Failed observations are missing, not absent features.</p>'
page+='<h2>Page retrieval outcomes</h2>'+table(['Client','Outcome','Targets'],[[c,state,n] for c in ['http','browser'] for state,n in summary[c+'_states'].items()])
page+='<h2>Page measurements</h2>'+table(['Measure','Count','Eligible pages','Percent'],[[r['measure'],r['n'],r['denominator'],round(r['percent'],1) if r['percent'] is not None else 'missing'] for r in summary['headline_components']])
page+=f'<h2>Redirects and convergence</h2><p>Measured browser observations represent {len(destinations)} distinct final document URLs (fragment removed). {len(collisions)} destination groups have multiple listed targets. {summary["nonroot_targets_ending_at_root"]} nonroot targets ended at a root path. Targets remain separate in the main dataset.</p>'
page+='<h2>Separate analysis layers</h2>'+table(['Table','Unit and purpose'],[['page_metrics.csv','One row per distinct listed URL; new page measurements only'],['program_links.csv','All program records linking page_id and domain_origin_id'],['origin_policy.csv','Historical origin-level robots/discovery context; not path-specific permission'],['homepage_reference.csv','Preserved prior homepage results, including original Lighthouse/Cloudflare scores; not page scores']])
files=['page_metrics.csv','program_links.csv','origin_policy.csv','homepage_reference.csv','page_data_dictionary.csv','page_component_summary.csv','program_strata.csv','destination_convergence.csv','target_review_flags.csv','summary.json','manifest.json','protocol.json']
page+='<h2>Exports</h2><ul>'+''.join(f'<li><a href="{x}">{x}</a></li>' for x in files)+'</ul><p>No page-level Lighthouse score is inferred from a homepage. Exact-URL Lighthouse and Cloudflare results are in the separate vendor exports, reusing existing observations and scanning missing URLs only. No task discovery or task-completion trial was performed.</p></html>'
(RUN/'report.html').write_text(page)
print(json.dumps({k:summary[k] for k in ['targets','completed','http_states','browser_states','distinct_measured_browser_document_keys','nonroot_targets_ending_at_root','headline_components']},indent=2))

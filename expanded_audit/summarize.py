"""Compile a completed or partial run without overwriting the supplied study.

Uses Python standard library. Rates retain observation-specific denominators.
No overall score, readiness threshold, or patient-task outcome is constructed.
"""
import argparse
import csv
import gzip
import html
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from metadata import extract_metadata, VERSION as METADATA_VERSION

BASE=Path(__file__).resolve().parent
SOURCE=Path(json.loads((BASE/'config/source_manifest.json').read_text())['source_directory'])
ap=argparse.ArgumentParser();ap.add_argument('run');args=ap.parse_args()
RUN=Path(args.run).resolve()
def read_csv(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def save_csv(p,rows,fields=None):
    if fields is None:fields=list(dict.fromkeys(k for row in rows for k in row))
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();
        for row in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
frame=json.loads((BASE/'config/frame.json').read_text())
manifest=json.loads((RUN/'manifest.json').read_text())
catalog=read_csv(BASE/'measurement_catalogue.csv')
original={r['origin_id']:r for r in read_csv(SOURCE/'websites.csv')}
hospitals=read_csv(SOURCE/'hospitals.csv')
records={}
for p in sorted((RUN/'sites').glob('*.json')):
    r=json.loads(p.read_text())
    if r['fingerprint']!=manifest['fingerprint']:raise ValueError('mixed measurement versions')
    records[r['origin_id']]=r

rows=[]
for site in frame:
    r=records.get(site['origin_id']);old=original[site['origin_id']]
    row={k:site[k] for k in ['origin_id','website','site_id','n_hospitals','tiers']}
    row['new.scan_state']='completed' if r else 'not_attempted'
    for k in ['started_utc','finished_utc','duration_ms','collector_error','warnings']:
        row['new.'+k]=r.get(k) if r else None
    for profile in ['http','browser']:
        obs=r.get(profile,{}) if r else {}
        observation_fields=['state','status','url','duration_ms']+(['error'] if profile=='http' else ['navigation_error','challenge_encountered','challenge_resolved'])
        for k in observation_fields:
            row['new.'+profile+'.'+k]=obs.get(k)
        headers=obs.get('headers') or {}
        row['new.'+profile+'.last_modified_header']=headers.get('last-modified')
        row['new.'+profile+'.x_robots_tag']=headers.get('x-robots-tag')
        for header in ['last_modified_header','x_robots_tag']:
            row['new.'+profile+'.'+header+'_present']=bool(row['new.'+profile+'.'+header]) if obs.get('state')=='measured' else None
        url=urlparse(obs.get('url') or '')
        host=url.hostname
        row['new.'+profile+'_final_host_outside_frame_domain']=(host!=site['site_id'] and not host.endswith('.'+site['site_id'])) if host and url.scheme in ['http','https'] else None
    for k,v in (r.get('metrics',{}) if r else {}).items():row['new.'+k]=v
    # Resolve structured markup consistently from the preserved payload/DOM.
    # This extends coverage to microdata/RDFa without additional web requests.
    for profile,label,key in [('http','http','archive'),('browser','initial','initial_archive'),('browser','rendered','rendered_archive')]:
        obs=(r or {}).get(profile,{})
        archive=obs.get(key)
        if obs.get('state')!='measured' or not archive:continue
        body=gzip.decompress((RUN/archive['path']).read_bytes())
        encoding=obs.get('encoding','utf-8') if label!='rendered' else 'utf-8'
        try:document=body.decode(encoding,errors='replace')
        except LookupError:document=body.decode('utf-8',errors='replace')
        meta=extract_metadata(document)
        for k,v in meta.items():
            if k!='evidence':row['new.'+label+'_'+k]=v
        (RUN/'derived_metadata').mkdir(exist_ok=True)
        (RUN/'derived_metadata'/f"{site['origin_id']}.{label}.json").write_text(json.dumps(meta,indent=2))
    for k in ['cf_scan_status','cf_scanner_blocked','cf_block_kind','edge_block_confirmed','edge_block_tool','edge_block_cf_source','robots_determinate','robots_refuses_named_ai','robots_refuses_star_only','robots_refuses_training_only','lh_outcome','lh_challenge_passed','cf_content_site_score','lh_agentic_fraction','lh_accessibility','lh_timestamp_utc','cf_scan_time_utc']:
        row['existing.'+k]=old.get(k)
    for profile in ['initial','rendered']:
        row['new.'+profile+'_language_present']=bool(str(row.get('new.'+profile+'_language') or '').strip()) if row.get('new.'+profile+'_main_tokens') is not None else None
        count=row.get('new.'+profile+'_http_anchor_count')
        for measure in ['unnamed','generic_named']:
            value=row.get('new.'+profile+'_'+measure+'_http_anchor_count')
            row['new.'+profile+'_'+measure+'_http_anchor_fraction']=value/count if count and value is not None else None
    rows.append(row)
save_csv(RUN/'website_metrics.csv',rows)
by_id={r['origin_id']:r for r in rows}
hospital_rows=[]
for h in hospitals:
    row={k:h[k] for k in ['hospital_id','origin_id','cluster_id','tier','state','rural','safety_net','beds','ownership','descriptive_only','in_h4_population']}
    if h['origin_id'] in by_id:row.update({k:v for k,v in by_id[h['origin_id']].items() if k.startswith('new.') or k.startswith('existing.')})
    else:row['new.scan_state']='no_mapped_website'
    hospital_rows.append(row)
save_csv(RUN/'hospital_metrics.csv',hospital_rows)

# Complete column dictionary, including auxiliary evidence descriptors that are
# intentionally not promoted to separate readiness criteria in the catalogue.
spec_by_var={r['variable']:r for r in catalog}
codebook={}
for line in (SOURCE/'codebook.md').read_text().splitlines():
    match=re.match(r'^\| `([^`]+)` \| (.*?) \|',line)
    if match:codebook[match[1]]=match[2]
aux={'title':'Whitespace-normalized HTML title; not a validation of hospital identity',
     'main_selector':'Tag and optional ID of the main-text region selected by the extraction heuristic',
     'anchor_count':'Number of a[href] elements; all schemes included, rendered profile restricted to visible elements',
     'challenge_title_or_text':'Predefined challenge-title/main-text pattern flag; failed-page features are suppressed in exported measurements'}
administrative={'origin_id':'Stable source website-origin identifier','website':'Requested source website origin','site_id':'Original registrable domain (eTLD+1)',
 'n_hospitals':'Number of source hospital/program records mapping to this target origin','tiers':'Distinct source institutional tiers represented at this origin',
 'scan_state':'completed, not_attempted, or no_mapped_website','started_utc':'UTC start of the new observation','finished_utc':'UTC end of the new observation',
 'duration_ms':'Total observation duration in milliseconds, including both clients and extraction','collector_error':'Unexpected collector exception; missing measurements must not be interpreted as negative features',
 'warnings':'Technical capture warnings; retained as a JSON array','http.error':'Standalone HTTP client exception, if any','browser.navigation_error':'Browser navigation exception, if any'}
dictionary=[]
all_columns=list(dict.fromkeys(k for row in rows+hospital_rows for k in row))
for field in all_columns:
    variable=field.removeprefix('new.')
    spec=spec_by_var.get(variable)
    if spec:definition=spec['exact_definition'];availability=spec['availability'];domain=spec['domain']
    elif field.startswith('existing.'):
        definition=codebook.get(field.removeprefix('existing.'),'Original study field; see supplied codebook');availability='existing';domain='Original study'
    elif variable in administrative:
        definition=administrative[variable];availability='administrative';domain='Observation metadata'
    elif field in codebook:
        definition=codebook[field];availability='existing';domain='Frame and covariates'
    else:
        prefix=next((p for p in ['http','initial','rendered'] if variable.startswith(p+'_')),None)
        suffix=variable[len(prefix)+1:] if prefix else None
        if suffix in aux:definition=aux[suffix]+'; representation: '+prefix;availability='auxiliary_new_observation';domain='Observation metadata'
        elif prefix=='http' and (counterpart:=spec_by_var.get('initial_'+suffix)):
            definition=counterpart['exact_definition']+'; representation: separate HTTP response';availability='auxiliary_new_observation';domain=counterpart['domain']
        else:raise ValueError('Unspecified dataset column: '+field)
    dictionary.append(dict(field=field,definition=definition,availability=availability,domain=domain))
save_csv(RUN/'data_dictionary.csv',dictionary)

summary={'generated_utc':datetime.now(timezone.utc).isoformat(),'run_directory':str(RUN),'fingerprint':manifest['fingerprint'],
         'python_version':sys.version,
         'metadata_parser_version':METADATA_VERSION,'metadata_parser_sha256':hashlib.sha256((BASE/'metadata.py').read_bytes()).hexdigest(),
         'target_origins':len(frame),'completed_origins':len(records),'unattempted_origins':len(frame)-len(records),
         'hospital_records':len(hospitals),'mapped_hospital_records':sum(x['n_hospitals'] for x in frame),
         'http_states':dict(Counter((r.get('http') or {}).get('state','collector_error') for r in records.values())),
         'browser_states':dict(Counter((r.get('browser') or {}).get('state','collector_error') for r in records.values())),
         'catalogue_counts':dict(Counter(r['availability'] for r in catalog)),
         'interpretation':'Exploratory technical signals on homepages, without patient-task validation or a readiness cutoff'}
completed=[r for r in rows if r['new.scan_state']=='completed']
summary['paired_client_states']=dict(Counter((r.get('new.http.state') or 'collector_error')+' / '+(r.get('new.browser.state') or 'collector_error') for r in completed))
browser_measured=[r for r in rows if r.get('new.browser.state')=='measured']
summary['distinct_measured_browser_final_urls']=len({r.get('new.browser.url') for r in browser_measured})
summary['distinct_measured_browser_final_hosts']=len({urlparse(r.get('new.browser.url') or '').hostname for r in browser_measured})
flagged=[r for r in completed if r.get('new.browser_final_host_outside_frame_domain')]
summary['target_identity_flags']={'browser_final_host_outside_frame_domain':len(flagged),
 'among_measured_browser_pages':sum(r.get('new.browser.state')=='measured' for r in flagged),
 'note':'Cross-domain redirects include legitimate rebranding and stale/unrelated destinations. Browser HTML success does not establish hospital identity; flags are not automatic exclusions.'}
save_csv(RUN/'target_identity_flags.csv',[{k:r.get(k) for k in ['origin_id','website','site_id','n_hospitals','new.browser.state','new.browser.url','new.rendered_title']} for r in flagged],
 ['origin_id','website','site_id','n_hospitals','new.browser.state','new.browser.url','new.rendered_title'])
summary['mapped_hospitals_at_measured_browser_origins']=sum(r['n_hospitals'] for r in rows if r.get('new.browser.state')=='measured')
compared=[r for r in hospital_rows if r['tier'] in ['nci','academic','large_community','small_community']]
summary['comparison_hospital_records']=len(compared)
summary['comparison_hospitals_at_measured_browser_origins']=sum(r.get('new.browser.state')=='measured' for r in compared)
summary['warnings']=dict(Counter(w.split(':',1)[0] for r in records.values() for w in r.get('warnings',[])))

stats=[]
for spec in catalog:
    if spec['availability'] not in ['new_scan','derived_new_scan']:continue
    key='new.'+spec['variable'];vals=[r[key] for r in rows if key in r and r[key] is not None]
    if not vals:continue
    item=dict(domain=spec['domain'],variable=spec['variable'],observed_n=len(vals),missing_n=len(frame)-len(vals),unit='website origin')
    if spec['variable'].endswith('.status'):
        item['value_counts']=dict(Counter(map(str,vals)))
    elif all(isinstance(v,(int,float)) for v in vals):
        item.update(present_or_positive_n=sum(v>0 for v in vals),present_or_positive_pct=100*sum(v>0 for v in vals)/len(vals),mean=statistics.mean(vals),median=statistics.median(vals),minimum=min(vals),maximum=max(vals))
    elif all(isinstance(v,list) for v in vals):
        item.update(present_or_positive_n=sum(bool(v) for v in vals),present_or_positive_pct=100*sum(bool(v) for v in vals)/len(vals))
    else:item['value_counts']=dict(Counter(map(str,vals)))
    stats.append(item)
save_csv(RUN/'component_summary.csv',stats)
summary['components']=stats

# Existing per-audit status inventory, using the study's retained base attempts.
inventory=defaultdict(Counter)
with gzip.open(SOURCE/'checks_long.csv.gz','rt',newline='') as f:
    for r in csv.DictReader(f):
        o=original.get(r['origin_id'])
        if r['origin_id'] not in by_id or not o or r['tool']!='lighthouse':continue
        expected='AC-2026-11-25' if o['block']=='AC' else 'T0-2026-11-18'
        if r['run_id']!=expected or r['attempt']!=o['lh_base_attempt']:continue
        inventory[r['check_id']][r['status'] or 'missing_status']+=1
save_csv(RUN/'existing_audit_inventory.csv',[dict(audit=k,**v) for k,v in sorted(inventory.items())])

# Hospital-weighted descriptive strata. Shared websites are repeated by design;
# these are descriptive counts, not independent-site statistical tests.
group_stats=[]
features={
 'browser_html_measured':lambda r:None if r.get('new.scan_state')!='completed' else r.get('new.browser.state')=='measured',
 'http_html_measured':lambda r:None if r.get('new.scan_state')!='completed' else r.get('new.http.state')=='measured',
 'rendered_schema_org_present':lambda r:None if r.get('new.rendered_jsonld_schema_context_block_count') is None else r['new.rendered_jsonld_schema_context_block_count']>0,
 'rendered_medical_schema_present':lambda r:None if r.get('new.rendered_medical_schema_object_count') is None else r['new.rendered_medical_schema_object_count']>0,
 'rendered_valid_canonical_present':lambda r:None if r.get('new.rendered_canonical_valid_http_count') is None else r['new.rendered_canonical_valid_http_count']>0,
 'initial_html_token_coverage':lambda r:r.get('new.initial_html_token_coverage'),
 'rendered_unnamed_http_anchor_fraction':lambda r:r.get('new.rendered_unnamed_http_anchor_fraction'),
}
for group in ['tier','rural','safety_net']:
    for level in sorted({r[group] or 'missing' for r in compared}):
        subset=[r for r in compared if (r[group] or 'missing')==level]
        for feature,fn in features.items():
            vals=[v for r in subset if (v:=fn(r)) is not None]
            group_stats.append(dict(group=group,level=level,feature=feature,hospital_records=len(subset),observed_n=len(vals),missing_n=len(subset)-len(vals),clusters_n=len({r['cluster_id'] for r in subset if fn(r) is not None}),mean=statistics.mean(vals) if vals else None,unit='hospital record, website-inherited'))
save_csv(RUN/'hospital_strata.csv',group_stats)

# A short table of interpretable observations, always keeping the denominator.
headlines=[]
for label,key,predicate in [
 ('Explicit schema.org JSON-LD context','new.rendered_jsonld_schema_context_block_count',lambda v:v>0),
 ('Schema.org markup in JSON-LD, microdata or RDFa','new.rendered_schema_any_format_present',bool),
 ('Medical entity in schema.org JSON-LD','new.rendered_medical_schema_object_count',lambda v:v>0),
 ('Medical entity exposing name, telephone and address','new.rendered_medical_schema_name_telephone_address_count',lambda v:v>0),
 ('At least one invalid JSON-LD block','new.rendered_jsonld_invalid_count',lambda v:v>0),
 ('Syntactically valid HTTP(S) canonical','new.rendered_canonical_valid_http_count',lambda v:v>0),
 ('More than one distinct canonical target','new.rendered_canonical_distinct_valid_count',lambda v:v>1),
 ('At least one parseable machine-readable date','new.rendered_machine_date_iso_count',lambda v:v>0),
 ('At least one unnamed visible HTTP anchor (DOM proxy)','new.rendered_unnamed_http_anchor_count',lambda v:v>0),
 ('At least one generic visible HTTP anchor name','new.rendered_generic_named_http_anchor_count',lambda v:v>0),
]:
    vals=[r[key] for r in rows if r.get(key) is not None];n=sum(predicate(v) for v in vals)
    headlines.append(dict(measure=label,n=n,denominator=len(vals),percent=100*n/len(vals) if vals else None))
summary['headline_components']=headlines
coverage=[r['new.initial_html_token_coverage'] for r in rows if r.get('new.initial_html_token_coverage') is not None]
summary['same_navigation_text_coverage']={'n':len(coverage),'median':statistics.median(coverage) if coverage else None,'below_25_percent':sum(v<.25 for v in coverage),'below_75_percent':sum(v<.75 for v in coverage),'rendered_pages_below_50_tokens':sum(r.get('new.rendered_main_tokens') is not None and r['new.rendered_main_tokens']<50 for r in rows),'note':'Descriptive cut points only; no validated ready/not-ready threshold'}
(RUN/'summary.json').write_text(json.dumps(summary,indent=2))
awaited_files=['metadata.py','summarize.py','prepare.py','measurement_catalogue.csv','measurement_catalogue.json']
summary['processing_sha256']={name:hashlib.sha256((BASE/name).read_bytes()).hexdigest() for name in awaited_files}
for name in awaited_files:
    (RUN/'code').mkdir(exist_ok=True)
    (RUN/'code'/name).write_bytes((BASE/name).read_bytes())
(RUN/'summary.json').write_text(json.dumps(summary,indent=2))

def table(headers,body):
    return '<table><thead><tr>'+''.join('<th>'+html.escape(str(x))+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>' for row in body)+'</tbody></table>'
page='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Expanded oncology website technical audit</title><style>body{font:16px system-ui;line-height:1.5;max-width:1100px;margin:40px auto;padding:0 24px;color:#192332}h1{font-size:30px}h2{margin-top:32px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:8px 12px;border-bottom:1px solid #dce1e8}th{background:#eff2f6}code{font-size:13px}a{color:#205a8f}.note{color:#536070}</style><h1>Expanded oncology website technical audit</h1>'''
page+=f'<p>{len(records)} of {len(frame)} active website origins have completed records. The frame maps to 1,361 of 1,374 hospital/program records; 13 have no mapped website. Measurements are exploratory observations of public homepages.</p>'
page+='<h2>Client observations</h2>'+table(['Client','Outcome','Origins'],[[client,state,n] for client in ['http','browser'] for state,n in summary[client+'_states'].items()])
page+=f'<p class="note">Target identity remains unvalidated: {len(flagged)} origins redirected outside their original registrable domain, including {summary["target_identity_flags"]["among_measured_browser_pages"]} measured browser pages. These include legitimate rebranding and stale/unrelated destinations. All-target summaries below are exploratory; HTTP success alone does not confirm the intended hospital website. See <a href="target_identity_flags.csv">target identity flags</a>.</p>'
page+='<h2>Machine-readable features</h2>'+table(['Observation','Origins','Eligible denominator','Percent'],[[r['measure'],r['n'],r['denominator'],f"{r['percent']:.1f}%" if r['percent'] is not None else 'unavailable'] for r in headlines])
page+='<h2>Content exposure</h2><p>'+html.escape(json.dumps(summary['same_navigation_text_coverage']))+'</p>'
page+='<p class="note">Coverage is multiset overlap of initial-HTML tokens with rendered main-text tokens from the same browser navigation. At least 50 rendered tokens are required. Content extraction is a reproducible proxy, not a validated task-performance measure. Failures remain missing and are not counted as absent metadata.</p>'
page+='<h2>Measurements and exports</h2><ul>'+''.join(f'<li><a href="{x}">{x}</a></li>' for x in ['website_metrics.csv','hospital_metrics.csv','data_dictionary.csv','component_summary.csv','hospital_strata.csv','existing_audit_inventory.csv','summary.json','manifest.json','protocol.json'])+'</ul>'
page+='<p>No patient-task discovery, clinical accuracy assessment, agent task-completion trial, or new aggregate score was performed. Hospital strata inherit website measurements; shared sites are not independent observations.</p></html>'
(RUN/'report.html').write_text(page)
print(json.dumps({k:summary[k] for k in ['completed_origins','target_origins','http_states','browser_states','mapped_hospitals_at_measured_browser_origins','same_navigation_text_coverage','headline_components']},indent=2))

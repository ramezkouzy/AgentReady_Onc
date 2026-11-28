"""Consolidate exact-URL reused and new Lighthouse/Cloudflare observations."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import html
import shutil
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
BASE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--partial',action='store_true');args=ap.parse_args()
RUN=BASE/'runs/pages_full_v2'
CF=BASE/'runs/cloudflare_pages_delta_v6';LH=BASE/'runs/lighthouse_pages_delta_v1'
OUT=BASE.parent/'outputs/page_vendor_results';OUT.mkdir(parents=True,exist_ok=True)
frame=json.loads((RUN/'frame.json').read_text())
source_spec=json.loads((RUN/'source_manifest.json').read_text())
with (Path(source_spec['source_directory'])/'websites.csv').open(newline='') as f:original_web={r['origin_id']:r for r in csv.DictReader(f)}
plan_dir=CF/'reuse_plan'
plans={tool:{r['page_id']:r for r in json.loads((plan_dir/(tool+'_plan.json')).read_text())} for tool in ['cloudflare','lighthouse']}
PROFILE=['robotsTxt','sitemap','linkHeaders','markdownNegotiation','robotsTxtAiRules','contentSignals','dnsAid']
ORIGIN_CHECKS={'robotsTxt','sitemap','dnsAid','robotsTxtAiRules','contentSignals','webBotAuth','apiCatalog','oauthDiscovery','authMd','mcpServerCard','a2aAgentCard','agentSkills','ard','personalAgentProtocol','mpp','ucp','acp','ap2'}
PAGE_CHECKS={'linkHeaders','markdownNegotiation','webMcp'}
def load(path):
    p=Path(path)
    if p.suffix=='.gz':return json.loads(gzip.decompress(p.read_bytes()))
    return json.loads(p.read_text())
def save(name,rows,fields=None):
    if fields is None:fields=list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
        for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in r.items()})
def urlkey(url):
    try:
        u=urlsplit(url)
        return urlunsplit((u.scheme.lower(),u.netloc.lower(),u.path or '/',u.query,'')) if u.scheme in ['http','https'] else None
    except ValueError:return None
def source_for(tool,p):
    plan=plans[tool][p['page_id']]
    if plan['action']=='invalid_url':return None,None,'invalid_url',None
    if plan['action']=='reuse_existing':
        src=plan['source'];return load(src['source_file']),src,src['source_kind'],Path(src['source_file'])
    directory=CF if tool=='cloudflare' else LH
    alias=plan['action']=='reuse_scheduled_url'
    source_id=plan['source']['source_page_id'] if alias else p['page_id']
    path=directory/'sites'/f"{source_id}.json"
    if path.exists():
        kind='shared_exact_url_delta' if alias else 'new_delta_scan'
        return load(path),dict(source_kind=kind,source_file=str(path)),kind,path
    return None,None,'pending',None
page_rows=[];lh_audits=[];cf_checks=[];provenance=[];lh_descriptions=defaultdict(set)
for p in frame:
    row=dict(page_id=p['page_id'],listed_url=p['listed_url'],target_url=p['target_url'])
    for tool in ['lighthouse','cloudflare']:
        record,source,kind,source_path=source_for(tool,p)
        row[tool+'.source_kind']=kind
        if source_path:
            provenance.append(dict(page_id=p['page_id'],tool=tool,source_kind=kind,source_file=str(source_path),source_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),source_origin_id=source.get('source_origin_id')))
        if record is None:row[tool+'.state']=kind;continue
        original=kind=='original_project'
        if tool=='lighthouse':
            if original:
                report_path=Path(source['report_file']) if source.get('report_file') else None
                lhr=load(report_path) if report_path and report_path.exists() else None
                state={'measured':'measured','edge_blocked':'historical_edge_blocked','error':'lighthouse_error'}.get(record.get('outcome'),'unknown_source_outcome')
                final=(lhr or {}).get('finalDisplayedUrl') or record.get('page',{}).get('final_url')
                http_status=(record.get('main_document') or {}).get('status')
                timestamp=record.get('started_utc')
                runtime_error=(lhr or {}).get('runtimeError') or record.get('error')
            else:
                report_ref=record.get('report');report_path=source_path.parent.parent/report_ref['path'] if report_ref else None
                lhr=load(report_path) if report_path and report_path.exists() else None
                state=record.get('state','unknown');final=record.get('final_url');http_status=record.get('http_status');timestamp=record.get('started_utc');runtime_error=record.get('runtime_error') or record.get('error')
            row.update({'lighthouse.state':state,'lighthouse.observation_time':timestamp,'lighthouse.final_url':final,
                'lighthouse.http_status':http_status,'lighthouse.runtime_error':runtime_error,
                'lighthouse.version':(lhr or {}).get('lighthouseVersion'),
                'lighthouse.accessibility_score':(lhr or {}).get('categories',{}).get('accessibility',{}).get('score') if state=='measured' else None,
                'lighthouse.agentic_category_score':(lhr or {}).get('categories',{}).get('agentic-browsing',{}).get('score') if state=='measured' else None,
                'lighthouse.single_run_cls':(lhr or {}).get('audits',{}).get('cumulative-layout-shift',{}).get('numericValue') if state=='measured' else None,
                'lighthouse.report_file':str(report_path) if report_path else None})
            if report_path and lhr:
                content=gzip.decompress(report_path.read_bytes()) if report_path.suffix=='.gz' else report_path.read_bytes()
                row['lighthouse.report_sha256']=hashlib.sha256(content).hexdigest()
            if lhr:
                cat=defaultdict(list)
                for category,c in lhr.get('categories',{}).items():
                    for ref in c.get('auditRefs',[]):cat[ref['id']].append(category)
                for aid,audit in lhr.get('audits',{}).items():
                    if audit.get('description'):lh_descriptions[aid].add(audit['description'])
                    mode=audit.get('scoreDisplayMode');score=audit.get('score')
                    scope='origin_convention' if aid in ['llms-txt','ard-schema'] else 'page'
                    applicable=state=='measured' and mode not in ['notApplicable','informative','manual','error'] and score is not None
                    lh_audits.append(dict(page_id=p['page_id'],source_kind=kind,source_state=state,observation_time=timestamp,
                        audit_id=aid,scope=scope,categories=cat.get(aid,[]),score=score,score_display_mode=mode,
                        applicable_measured_observation=applicable,passed_ge_0_9=score>=.9 if applicable else None,
                        numeric_value=audit.get('numericValue'),numeric_unit=audit.get('numericUnit'),
                        details_item_count=len(audit['details']['items']) if isinstance((audit.get('details') or {}).get('items'),list) else None,
                        error_message=audit.get('errorMessage'),report_file=str(report_path)))
        else:
            if original:
                raw=record;agent=((raw.get('meta') or {}).get('processors') or {}).get('agentReadiness');timestamp=raw.get('task',{}).get('time');scan_id=raw.get('task',{}).get('uuid')
                source_blocked=source.get('source_scanner_blocked')=='True'
            else:
                ref=record.get('raw_result');raw=load(source_path.parent.parent/ref['path']) if ref else record
                agent=record.get('agent_readiness') or ((raw.get('meta') or {}).get('processors') or {}).get('agentReadiness')
                timestamp=record.get('submitted_utc') or raw.get('task',{}).get('time');scan_id=record.get('scan_uuid') or raw.get('task',{}).get('uuid');source_blocked=False
            page=raw.get('page') or {};task=raw.get('task') or {};status=page.get('status')
            try:status=int(status)
            except (ValueError,TypeError):status=None
            final=page.get('url');origin=urlkey(final)
            if origin:
                u=urlsplit(origin);origin=urlunsplit((u.scheme,u.netloc,'','',''))
            check_groups=(agent or {}).get('checks') or {}
            checks={key:(value or {}) for group,items in check_groups.items() for key,value in (items or {}).items()}
            state='measured' if task.get('success') is True and status is not None and 200<=status<300 and checks else 'scan_failed_or_checks_missing'
            if status is not None and not 200<=status<300:state='http_error'
            if source_blocked:state='historical_scanner_blocked'
            if record.get('task_url_matches_submission') is False:state='submitted_url_mismatch'
            if record.get('state') in ['api_url_rejected','api_submission_uncertain']:state=record['state']
            statuses=[checks.get(k,{}).get('status') for k in PROFILE]
            valid=state=='measured' and all(x in ['pass','fail','neutral'] for x in statuses)
            nonneutral=sum(x!='neutral' for x in statuses) if valid else 0
            profile_score=math.floor(100*statuses.count('pass')/nonneutral+.5) if nonneutral else None
            scanner=raw.get('scanner') or {}
            prior_metadata=original_web.get(source.get('source_origin_id'),{}) if original else {}
            scanner_country=scanner.get('country') or prior_metadata.get('cf_scanner_country') or None
            row.update({'cloudflare.state':state,'cloudflare.scan_uuid':scan_id,'cloudflare.observation_time':timestamp,
                'cloudflare.report_url':task.get('reportURL') if urlsplit(task.get('reportURL') or '').hostname=='radar.cloudflare.com' else None,
                'cloudflare.api_status':record.get('api_status'),'cloudflare.api_errors':record.get('api_errors'),'cloudflare.api_attempt_time':(record.get('api_attempt_utc') or record.get('finished_utc')) if record.get('api_status') else None,'cloudflare.task_success':task.get('success'),'cloudflare.http_status':status,'cloudflare.final_url':final,
                'cloudflare.effective_origin':origin,'cloudflare.scanner_country':scanner_country,'cloudflare.scanner_colo':scanner.get('colo') or prior_metadata.get('cf_scanner_colo'),
                'cloudflare.scanner_country_source':'raw_scan' if scanner.get('country') else 'provided_dataset' if scanner_country else 'not_reported',
                'cloudflare.level':(agent or {}).get('level'),'cloudflare.level_name':(agent or {}).get('levelName'),
                'cloudflare.is_commerce':(agent or {}).get('isCommerce'),'cloudflare.content_site_seven_check_score':profile_score,
                'cloudflare.profile_all_seven_determinate':valid,'cloudflare.returned_check_count':len(checks),
                'cloudflare.check_set_sha256':hashlib.sha256(json.dumps(sorted(checks)).encode()).hexdigest(),
                'cloudflare.visibility':task.get('visibility') or record.get('visibility'),
                'cloudflare.historical_scanner_block_flag':source_blocked if original else None})
            raw_path=source_path if original else source_path.parent.parent/record['raw_result']['path'] if record.get('raw_result') else None
            if raw_path:
                content=gzip.decompress(raw_path.read_bytes()) if raw_path.suffix=='.gz' else raw_path.read_bytes()
                row['cloudflare.raw_result_file']=str(raw_path);row['cloudflare.raw_result_sha256']=hashlib.sha256(content).hexdigest()
            for group,items in check_groups.items():
                for cid,check in (items or {}).items():
                    check=check or {};evidence=check.get('evidence') or []
                    urls=sorted({e['request']['url'] for e in evidence if isinstance(e.get('request'),dict) and e['request'].get('url')})
                    scope='origin_or_domain' if cid in ORIGIN_CHECKS else 'page_document' if cid in PAGE_CHECKS else 'mixed_or_unspecified'
                    cf_checks.append(dict(page_id=p['page_id'],scan_uuid=scan_id,source_kind=kind,source_state=state,observation_time=timestamp,effective_origin=origin,
                        check_group=group,check_id=cid,scope=scope,status=check.get('status'),message=check.get('message'),
                        in_fixed_content_site_profile=cid in PROFILE,request_urls=urls,
                        evidence_requests_target_document=any(urlkey(url) in {urlkey(p['target_url']),urlkey(final or '')} for url in urls),
                        evidence_count=len(evidence),duration_ms=check.get('durationMs')))
    page_rows.append(row)
if not args.partial:
    assert all(r.get(tool+'.state')!='pending' for r in page_rows for tool in ['cloudflare','lighthouse']),'Vendor scans still pending'
save('page_vendor_metrics.csv',page_rows)
save('lighthouse_audits_long.csv',lh_audits)
save('cloudflare_checks_long.csv',cf_checks)
save('cloudflare_page_checks.csv',[r for r in cf_checks if r['scope']!='origin_or_domain'])
save('cloudflare_origin_observations.csv',[r for r in cf_checks if r['scope']=='origin_or_domain'])
# Timestamp-based origin summary; do not inflate its denominator by page count.
latest={};hist=defaultdict(list)
for r in cf_checks:
    if r['scope']!='origin_or_domain' or not r['effective_origin']:continue
    k=(r['effective_origin'],r['check_id']);hist[k].append(r)
    if k not in latest or ((r['observation_time'] or ''),r['scan_uuid'] or '')>((latest[k]['observation_time'] or ''),latest[k]['scan_uuid'] or ''):latest[k]=r
origin_rows=[]
for k,r in sorted(latest.items()):
    origin_rows.append({**r,'observations_n':len({x['scan_uuid'] for x in hist[k]}),'listed_target_links_n':len(hist[k]),'distinct_statuses':sorted({x['status'] for x in hist[k] if x['status'] is not None}),
        'selection':'Latest timestamp, including missing/error outcomes; no selection by success'})
save('cloudflare_origin_latest.csv',origin_rows)
save('vendor_source_provenance.csv',provenance)
audit_summary=[]
for aid in sorted({r['audit_id'] for r in lh_audits}):
    subset=[r for r in lh_audits if r['audit_id']==aid];applicable=[r for r in subset if r['applicable_measured_observation']]
    audit_summary.append(dict(audit_id=aid,scope=subset[0]['scope'],reported_observations=len(subset),applicable_measured_n=len(applicable),passed_n=sum(r['passed_ge_0_9'] for r in applicable),
        score_display_modes=dict(Counter(r['score_display_mode'] for r in subset)),description='\n\n'.join(sorted(lh_descriptions[aid])),description_variants=len(lh_descriptions[aid])))
save('lighthouse_audit_summary.csv',audit_summary)
summary=dict(generated_utc=datetime.now(timezone.utc).isoformat(),targets=1204,
    lighthouse=dict(source_kinds=dict(Counter(r['lighthouse.source_kind'] for r in page_rows)),states=dict(Counter(r['lighthouse.state'] for r in page_rows)),retained_audit_rows=len(lh_audits)),
    cloudflare=dict(source_kinds=dict(Counter(r['cloudflare.source_kind'] for r in page_rows)),states=dict(Counter(r['cloudflare.state'] for r in page_rows)),retained_check_rows=len(cf_checks),
        origin_latest_rows=len(origin_rows),distinct_effective_origins=len({r['effective_origin'] for r in origin_rows}),
        observed_scanner_countries=dict(Counter(r.get('cloudflare.scanner_country') or 'not_reported' for r in page_rows if r['cloudflare.source_kind'] not in ['pending','invalid_url']))),
    reuse_plan=json.loads((plan_dir/'summary.json').read_text()),
    interpretation='Exact-URL historical and new observations combined with explicit source and date. No same-domain imputation. Missing values and tool failures are not failed technical criteria. Domain checks are not counted as independent page-level findings.')
for tool in ['lighthouse','cloudflare']:
    selected=[r for r in provenance if r['tool']==tool]
    summary[tool]['distinct_selected_source_files']=len({r['source_file'] for r in selected})
    summary[tool]['source_file_links']=len(selected)
summary['cloudflare']['reported_visibility']=dict(Counter(r.get('cloudflare.visibility') or 'not_reported' for r in page_rows if r['cloudflare.source_kind'] not in ['pending','invalid_url']))
(OUT/'summary.json').write_text(json.dumps(summary,indent=2))
definitions={
 'page_id':'Stable identifier for the exact listed URL; joins the technical page and program-link tables.',
 'listed_url':'Original listed URL, trimmed at its ends only.',
 'target_url':'Directed request URL, retaining the listed path and query.',
 'source_kind':'original_project, current_session_completed, new_delta_scan, shared_exact_url_delta, pending or invalid_url. Historical retained attempts win; no success-based selection.',
 'state':'Observation outcome. Failed, blocked, rejected and pending observations have missing scores; they are not absent technical features.',
 'observation_time':'Reported scan/submission start time, UTC. Original and new waves remain distinguishable.',
 'final_url':'Final document URL reported by this tool, without replacing the listed target.',
 'http_status':'Observed main document HTTP status when reported; missing does not imply 200.',
 'runtime_error':'Lighthouse runtime or collection error, retained as returned.',
 'version':'Lighthouse version reported by the raw report.',
 'accessibility_score':'Official Lighthouse accessibility category score (0–1), only for measured observations.',
 'agentic_category_score':'Official Lighthouse agentic-browsing category score (0–1), only for measured observations.',
 'single_run_cls':'Single-run cumulative layout shift from the raw report; not the original study median over repeats.',
 'report_file':'Absolute path to the retained full Lighthouse report; references original files when reused.',
 'report_sha256':'SHA-256 of uncompressed full Lighthouse report bytes.',
 'scan_uuid':'Accepted Cloudflare URL Scanner report UUID; blank for URL validation rejection.',
 'report_url':'Saved provider link to the Cloudflare Radar report, when supplied. Blank without a report link.',
 'api_status':'HTTP status of a definitive API URL-validation rejection; not the hospital response status.',
 'api_errors':'Cloudflare API validation or server-error messages. A server error does not establish whether a scan was created.',
 'api_attempt_time':'Recorded API response or uncertain-attempt time, UTC, when an API error occurred. This is not a completed-scan start time.',
 'task_success':'Cloudflare task success value as returned; separate from document HTTP status and check applicability.',
 'effective_origin':'Scheme and authority of Cloudflare’s final document URL, used to group origin/domain checks.',
 'scanner_country':'Scanner country as returned by the raw scan or provided source dataset, without inferring it from a data-center code.',
 'scanner_colo':'Scanner data-center code as reported, without inferring country.',
 'scanner_country_source':'raw_scan, provided_dataset or not_reported.',
 'level':'Cloudflare agent-readiness level, retained as returned; no new study threshold.',
 'level_name':'Cloudflare agent-readiness level name as returned.',
 'is_commerce':'Server commerce classification, not overridden by this analysis.',
 'content_site_seven_check_score':'100 × pass/(pass+fail), rounded half up, for the fixed seven-check Content Site profile; neutral omitted. Missing unless all seven are pass/fail/neutral on a measured scan and at least one is nonneutral. This profile combines page and origin checks and is not a page-access score.',
 'profile_all_seven_determinate':'All fixed profile checks have pass/fail/neutral status and the scan is measured.',
 'returned_check_count':'Number of checks returned by Cloudflare, including failures and neutral checks.',
 'check_set_sha256':'SHA-256 of the sorted JSON list of returned check IDs; exposes check-set changes across waves.',
 'visibility':'Report visibility returned by Cloudflare. User-authorized Public visibility is requested for new production scans; the provider’s reported value is retained.',
 'historical_scanner_block_flag':'Original retained study flag when reused; not reclassified as a confirmed new block.',
 'raw_result_file':'Absolute path to the retained Cloudflare response JSON; references original files when reused.',
 'raw_result_sha256':'SHA-256 of uncompressed Cloudflare response bytes.'}
dictionary=[]
for field in dict.fromkeys(k for r in page_rows for k in r):
    suffix=field.split('.',1)[-1]
    assert suffix in definitions,field
    dictionary.append(dict(table='page_vendor_metrics.csv',field=field,definition=definitions[suffix],unit='Exact submitted-URL scan observation; composite Cloudflare profile includes origin/domain conventions'))
save('vendor_data_dictionary.csv',dictionary)
long_definitions=[
 dict(table='lighthouse_audits_long.csv',unit='One reported audit per exact submitted-URL observation',definition='All reported audits retained. applicable_measured_observation requires measured state, a numeric score and a score display mode other than notApplicable/informative/manual/error. passed_ge_0_9 is a descriptive audit indicator, not a new composite index. Origin-convention audits remain labeled separately.'),
 dict(table='cloudflare_checks_long.csv',unit='One returned check per exact submitted-URL scan',definition='Returned status, message and evidence request URLs retained, including missing/error statuses. Scope is origin_or_domain, page_document, or mixed_or_unspecified. The fixed seven-check profile membership is explicit.'),
 dict(table='cloudflare_origin_latest.csv',unit='One effective-origin/check reporting context',definition='Grouped by the scan final-page origin and check ID. Request URLs identify the resources actually checked; this is not an independently validated origin-policy table. Latest timestamp includes missing/error outcomes, with distinct status history. observations_n counts unique scan UUIDs; listed_target_links_n separately counts linked listed spellings. Different page scans do not create independent origin policies. Equal origin is not proof of organization identity.'),
 dict(table='vendor_source_provenance.csv',unit='One selected tool source file per listed target',definition='Absolute selected source path and exact on-disk SHA-256. Raw report hashes appear separately in page_vendor_metrics.csv.')]
save('vendor_table_dictionary.csv',long_definitions)
(OUT/'workbook_inputs.json').write_text(json.dumps(dict(pages=page_rows,summary=summary,audit_summary=audit_summary,dictionary=dictionary,cloudflare_checks=cf_checks),ensure_ascii=False))
for name in ['summarize_page_vendors.py']:
    shutil.copyfile(BASE/name,OUT/name)
files=['page_vendor_metrics.csv','lighthouse_audits_long.csv','lighthouse_audit_summary.csv','cloudflare_checks_long.csv','cloudflare_page_checks.csv','cloudflare_origin_observations.csv','cloudflare_origin_latest.csv','vendor_source_provenance.csv','vendor_data_dictionary.csv','vendor_table_dictionary.csv','summary.json']
def table(headers,rows):
    return '<table><tr>'+''.join('<th>'+html.escape(str(v))+'</th>' for v in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in r)+'</tr>' for r in rows)+'</table>'
report='<!doctype html><html lang="en"><meta charset="utf-8"><title>Exact-URL Lighthouse and Cloudflare results</title><style>body{font:16px system-ui;max-width:1100px;margin:40px auto;padding:0 24px;color:#24374b;line-height:1.5}table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #dce2e8}th{background:#edf2f6}</style><h1>Exact-URL Lighthouse and Cloudflare results</h1>'
report+='<p>Existing exact submitted-URL observations are reused, including failed observations. Only missing URLs receive new submissions. Paths and queries remain distinct. The frame contains 1,204 listed targets; six cannot be requested.</p>'
report+='<h2>Observation sources</h2>'+table(['Tool','Source','Listed targets'],[[tool,kind,n] for tool in ['lighthouse','cloudflare'] for kind,n in summary[tool]['source_kinds'].items()])
report+='<h2>Outcomes</h2>'+table(['Tool','Outcome','Listed targets'],[[tool,state,n] for tool in ['lighthouse','cloudflare'] for state,n in summary[tool]['states'].items()])
report+='<p>Historical and current collection waves retain dates and provenance. No shared-domain or redirect-destination imputation is used. Failed scans are missing measurements. Historical block flags retain their original definitions; these new single attempts do not confirm persistent or AI-specific denial.</p><p>Cloudflare origin/domain checks are exported separately from page-document checks. The seven-check Content Site profile mixes scopes and is descriptive. Lighthouse CLS is a single-run observation, separate from the earlier repeated-measure median.</p><h2>Exports</h2><ul>'
report+=''.join('<li><a href="'+f+'">'+f+'</a></li>' for f in files)+'</ul></html>'
(OUT/'report.html').write_text(report)
print(json.dumps(summary,indent=2))

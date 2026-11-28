"""Extract study-plan variables from archived evidence. Never issues requests."""
import csv
import gzip
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
from lxml import html as lxml_html
from dateutil.parser import parse as parse_date
from composite_measures import DOMAINS, WEIGHTS, RETRIEVAL, TRAINING, origin, document_key, policy, tri_and, tri_or, check_value

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/'expanded_audit/runs/pages_full_v2'
OUT=ROOT/'outputs/analysis_2026_11_28'
SOURCE=Path(json.loads((PAGE/'source_manifest.json').read_text())['source_directory'])
RAW=Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_raw')
def csvread(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def dump(name,x): (OUT/name).write_text(json.dumps(x,indent=2,allow_nan=False))

spec=dict(version='exploratory-composite-1.0',analysis_date='2026-11-28',
          domains={name:25 for name in DOMAINS},component_weights={k:v[1] for k,v in WEIGHTS.items()},
          primary='Sum of all 15 observed weighted components; complete 100-point measurements only',
          secondary='Sum of four separately prorated domain scores; each domain must have at least 20/25 observed possible points',
          unknowns='Not zero. Export known-point lower and unknown-point upper bounds for every URL.',
          assumptions=dict(llms_token_ceiling=32768,llms_token_estimator='ceil(recorded content_length / 4); approximate, not tokenizer output',
          ssr='clip(raw HTTP clean-main-text Unicode character count / rendered count, 0, 1); require same final document and >=50 rendered tokens',
          semantics='7 * mean(main landmark, nav landmark, exactly one visible H1, labeled-control proportion). No eligible controls => proportion 1.',
          controls='DOM structural naming proxy from archived rendered HTML; external CSS, closed shadow DOM and full accessible-name computation unavailable',
          efficiency='5 * clip(raw HTTP clean-main-text UTF-8 bytes / raw HTML bytes, 0, 1)',
          healthcare_types=['Hospital','MedicalOrganization','Physician','FAQPage','Organization','MedicalClinic','MedicalBusiness'],
          markdown='Cloudflare target-page Markdown negotiation check; /index.md fallback was not separately measured',
          temporal='Parseable HTTP Last-Modified, schema dateModified, time datetime, or visible Updated/Modified/Reviewed date. Presence, not recency.',
          root_source='Retain original mapped-origin base scan, including failures; use earliest selected page scan only for origins without an original base scan. Match actual resource origin.',
          robots='Evaluate full archived processor rules at the observed page path+query for the exact three plan tokens. 403/429/5xx are unknown, not inferred permission.',
          protocol='Any valid checked MCP server card, API catalog, OAuth discovery/protected-resource manifest, or archived nonempty WebMCP toolname attribute.',
          status='Exploratory operationalization chosen after data collection; not preregistered or clinically validated'))
dump('composite_scoring_spec.json',spec)
hashes={}
def load(p):
    p=Path(p);body=p.read_bytes();hashes[str(p)]=hashlib.sha256(body).hexdigest()
    return json.loads(gzip.decompress(body) if p.suffix=='.gz' else body)
def archive(ref):
    if not ref:return None
    p=PAGE/ref['path'];body=p.read_bytes();hashes[str(p)]=hashlib.sha256(body).hexdigest()
    data=gzip.decompress(body)
    assert hashlib.sha256(data).hexdigest()==ref['sha256']
    return data
def flatten(raw):
    return {k:v for group in ((((raw.get('meta') or {}).get('processors') or {}).get('agentReadiness') or {}).get('checks') or {}).values() for k,v in group.items()}
def fetch_status(check,o,path='/robots.txt'):
    e=[e for e in (check or {}).get('evidence',[]) if e.get('action')=='fetch' and
       origin((e.get('request') or {}).get('url'))==o and urlsplit((e.get('request') or {}).get('url','')).path==path]
    return ((e[-1].get('response') or {}).get('status'),e[-1]) if e else (None,None)

# Base-origin records win independently of result, matching the existing reuse policy.
origins={};worker_candidates={}
for w in csvread(SOURCE/'websites.csv'):
    run='AC-2026-11-25' if w['block']=='AC' else 'T0-2026-11-18'
    f=RAW/run/'cloudflare'/f"{w['origin_id']}_a1.json";o=origin(w['website'])
    if f.exists() and o and o not in origins:
        raw=load(f);assert raw.get('task',{}).get('uuid')==w['cf_scan_uuid']
        origins[o]=(raw,str(f),'original_base')
    attempt=int(float(w['lh_base_attempt'] or 1));suffix='' if attempt==1 else '.a'+str(attempt)
    f=RAW/run/'lighthouse'/f"{w['origin_id']}{suffix}.worker.json"
    if f.exists():
        raw=load(f);fc=(raw.get('fetch_checks') or {}).get('llms_txt')
        if fc and origin(fc.get('url')):
            key=origin(fc['url'])
            if key not in worker_candidates:worker_candidates[key]=(fc,str(f),raw.get('started_utc'))
vendors=csvread(ROOT/'outputs/page_vendor_results/page_vendor_metrics.csv')
vendor_by_id={x['page_id']:x for x in vendors};page_raw={}
for v in sorted(vendors,key=lambda x:(x['cloudflare.observation_time'],x['page_id'])):
    f=Path(v['cloudflare.raw_result_file'])
    if not v['cloudflare.raw_result_file'] or not f.is_file():continue
    if str(f) not in page_raw:page_raw[str(f)]=load(f)
    raw=page_raw[str(f)];o=origin(raw.get('page',{}).get('url')) or origin(raw.get('task',{}).get('url'))
    if o and o not in origins:origins[o]=(raw,str(f),'first_selected_page_scan')

def parsed_rules(raw,check,o,status,event):
    if status in [404,410]:return {},'absent_404_410'
    if status!=200:return None,'unreadable_or_missing_status'
    proc=((raw.get('meta') or {}).get('processors') or {}).get('robotsTxt') or {}
    data=proc.get('data') or []
    if len(data)==1 and isinstance(data[0].get('rules'),dict):return data[0]['rules'],'full_processor_rules'
    response=(event or {}).get('response') or {};body=response.get('bodyPreview')
    if body is None or len(body)>=500 or body.rstrip().endswith('...') or '<html' in body.lower():return None,'no_full_rules'
    rules={};agents=[];seen_rule=False
    for line in body.splitlines():
        line=line.split('#',1)[0].strip()
        if ':' not in line:continue
        key,val=line.split(':',1);key=key.strip().lower();val=val.strip()
        if key=='user-agent':
            if seen_rule:agents=[];seen_rule=False
            agents.append(val)
            for a in agents:rules.setdefault(a,{'allow':[],'disallow':[]})
        elif key in ['allow','disallow'] and agents:
            seen_rule=True
            for a in agents:rules[a][key].append(val)
    return rules,'full_short_body'

root_rows=[];root_records={}
for o,(raw,file,kind) in sorted(origins.items()):
    checks=flatten(raw)
    rc=checks.get('robotsTxt') or checks.get('robotsTxtAiRules') or {}
    status,event=fetch_status(rc,o)
    if status is None:status,event=fetch_status(checks.get('robotsTxtAiRules'),o)
    rules,rule_source=parsed_rules(raw,rc,o,status,event)
    robots=1. if status==200 and rules is not None else 0. if status in [404,410] else None
    signal=0. if status in [404,410] else check_value(checks.get('contentSignals'),o) if status==200 else None
    sitemap=check_value(checks.get('sitemap'),o)
    protocol_values=[check_value(checks.get(k),o) for k in ['mcpServerCard','apiCatalog','oauthDiscovery','oauthProtectedResource']]
    llms=None;tokens=None;llms_reason='no_status_resolved_archive';llms_file=None
    if o in worker_candidates:
        fc,llms_file,llms_time=worker_candidates[o];s=fc.get('status');length=fc.get('content_length')
        llms_reason='status_'+str(s)
        if s in [404,410,204]:llms=0.
        elif s==200:
            if fc.get('body_kind')=='html' or fc.get('reason')=='soft_404':llms=0.;llms_reason='html_not_llms_text'
            elif isinstance(length,(int,float)) and fc.get('body_kind')=='text':
                tokens=math.ceil(length/4);llms=float(length>0 and tokens<=spec['assumptions']['llms_token_ceiling']);llms_reason='estimated_length_ceiling'
    record=dict(effective_origin=o,source_file=file,source_kind=kind,scan_uuid=(raw.get('task') or {}).get('uuid'),
                observed_time=(raw.get('task') or {}).get('time'),robots_http_status=status,robots_present=robots,
                rules_source=rule_source,content_signal=signal,sitemap=sitemap,root_protocol=tri_or(protocol_values),
                llms_within_ceiling=llms,llms_estimated_tokens=tokens,llms_evidence=llms_reason,llms_source_file=llms_file)
    root_rows.append(record);root_records[o]=(record,rules,protocol_values)
pd.DataFrame(root_rows).to_csv(OUT/'composite_origin_features.csv',index=False)

def hidden(el):
    for p in [el,*list(el.iterancestors())]:
        if 'hidden' in p.attrib or p.get('aria-hidden','').lower()=='true' or re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',p.get('style',''),re.I):return True
    return False
def controls(soup):
    text=lambda e:' '.join(e.itertext()).strip()
    ids={e.get('id'):e for e in soup.xpath('//*[@id]')}
    labels={}
    for e in soup.xpath('//label[@for]'):labels[e.get('for')]=labels.get(e.get('for'),False) or bool(text(e))
    elements=[e for e in soup.xpath('//input|//button|//select|//textarea') if e.get('type','').lower()!='hidden' and not hidden(e)]
    labeled=0
    for e in elements:
        refs=e.get('aria-labelledby','').split()
        aria=bool(e.get('aria-label','').strip() or any(i in ids and text(ids[i]) for i in refs))
        label=labels.get(e.get('id'),False) or any(p.tag=='label' and bool(text(p)) for p in e.iterancestors())
        native=bool(e.tag=='button' and (text(e) or any(i.get('alt','').strip() for i in e.xpath('.//img[@alt]'))))
        native=native or (e.tag=='input' and e.get('type','').lower() in ['submit','reset','button'] and bool(e.get('value','').strip()))
        native=native or (e.tag=='input' and e.get('type','').lower()=='image' and bool(e.get('alt','').strip()))
        labeled+=bool(aria or label or native)
    return len(elements),labeled
def valid_date(s):
    if not s:return False
    try:
        d=parse_date(s,fuzzy=False);return 1900<=d.year<=2100
    except (ValueError,TypeError,OverflowError):return False
def temporal(http,rendered,soup):
    last=(http.get('headers') or {}).get('last-modified')
    try:header=bool(last and parsedate_to_datetime(last))
    except (ValueError,TypeError,OverflowError):header=False
    dates=(rendered.get('evidence') or {}).get('dates') or []
    modified=any(x.get('source')=='jsonld.dateModified' and x.get('iso_parseable') for x in dates)
    times=any(valid_date(x.get('datetime')) for x in soup.xpath('//time[@datetime]') if not hidden(x) and
              (x.get('itemprop')=='dateModified' or re.search('updated|modified|reviewed',' '.join(x.getparent().itertext()),re.I)))
    text=rendered.get('main_text','')
    candidates=re.findall(r'(?:last\s+updated|updated|last\s+modified|reviewed)\s*[:\-]?\s*((?:[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})|(?:\d{4}-\d{2}-\d{2})|(?:\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}))',text,re.I)
    return float(header or modified or times or any(valid_date(x) for x in candidates))

rows=[];bot_rows=[]
for p in csvread(PAGE/'page_metrics.csv'):
    site=load(PAGE/'sites'/f"{p['page_id']}.json");h=site.get('http') or {};b=site.get('browser') or {};v=vendor_by_id[p['page_id']]
    values={k:None for k in WEIGHTS}
    status=h.get('status');state=h.get('state')
    if status is not None:
        values['access_http']=float(status==200 and state not in ['challenge_signature','extraction_error']) if status!=200 or state in ['measured','non_html','challenge_signature'] else None
    page_url=h.get('url') or b.get('url') or p['target_url'];o=origin(page_url)
    record,rules,root_protocols=root_records.get(o,({},None,[None]*4))
    for key in ['robots_present','content_signal','sitemap','llms_within_ceiling']:values[key]=record.get(key)
    policies={};sources={}
    if rules is not None:
        target=urlsplit(page_url);path=(target.path or '/')+('?' + target.query if target.query else '')
        for bot in RETRIEVAL+TRAINING+['chatgpt-user','perplexity-user']:
            result,rule_kind=policy(rules,bot,path);policies[bot]=float(result);sources[bot]=rule_kind
            bot_rows.append(dict(page_id=p['page_id'],effective_origin=o,path=path,bot=bot,permitted=result,
                                 rule_source=rule_kind,origin_source_file=record.get('source_file')))
    values['retrieval_allowed']=tri_and([policies.get(bot) for bot in RETRIEVAL])
    if not policies:policy_class='unknown'
    elif values['retrieval_allowed']==0:
        blocked=[bot for bot in RETRIEVAL if policies[bot]==0]
        policy_class='wildcard_blocks_plan_tokens_on_path' if len(blocked)==3 and all(sources[x]=='wildcard' for x in blocked) else 'named_rules_block_all_plan_tokens_on_path' if len(blocked)==3 else 'some_plan_tokens_blocked_on_path'
    else:policy_class='retrieval_allowed_training_blocked_on_path' if all(policies.get(bot)==0 for bot in TRAINING) else 'retrieval_allowed_training_mixed_on_path' if any(policies.get(bot)==0 for bot in TRAINING) else 'plan_and_training_tokens_allowed_on_path'
    http_evidence=rendered_evidence=None;soup=None;raw_body=None;main_count=nav_count=control_n=labeled_n=None
    server=(h.get('headers') or {}).get('server','').lower()
    detected=next((x for x in ['cloudflare','akamai','imperva','cloudfront','fastly'] if x in server),None)
    extra={'edge_signal':detected or ('not_detected' if status is not None else None)}
    if h.get('state')=='measured' and h.get('http_evidence'):
        http_evidence=json.loads(archive(h['http_evidence']));raw_body=archive(h.get('archive'))
        if raw_body:
            values['html_efficiency']=min(1.,len(http_evidence['main_text'].encode('utf-8'))/len(raw_body))
            extra['page_html_kb']=len(raw_body)/1024;extra['raw_main_text_characters']=len(http_evidence['main_text'])
            extra['estimated_html_tokens']=math.ceil(len(raw_body)/4)
            document=raw_body.decode(h.get('encoding') or 'utf-8',errors='replace').lower()
            markers={'WordPress':r'wp-content/|name=["\x27]generator["\x27][^>]*wordpress',
                     'Drupal':r'drupalsettings|sites/default/files/|data-drupal',
                     'Sitecore':r'sitecore|/-/media/', 'Adobe AEM':r'/etc\.clientlibs/|adobe experience manager|/content/dam/',
                     'Next.js':r'__next_data__|/_next/static/'}
            extra['cms_signatures']='; '.join(k for k,pattern in markers.items() if re.search(pattern,document)) or 'not_detected'
    if b.get('state')=='measured' and b.get('rendered_evidence'):
        rendered_evidence=json.loads(archive(b['rendered_evidence']));body=archive(b['rendered_archive'])
        soup=lxml_html.fromstring(body.decode('utf-8',errors='replace'))
        main_count=len([e for e in soup.xpath('//main|//*[@role="main"]') if not hidden(e)])
        nav_count=len([e for e in soup.xpath('//nav|//*[@role="navigation"]') if not hidden(e)])
        control_n,labeled_n=controls(soup);proportion=labeled_n/control_n if control_n else 1.
        values['semantic_controls']=(float(main_count>0)+float(nav_count>0)+float(rendered_evidence['h1_count']==1)+proportion)/4
        types=set(json.loads(p['page.rendered_schema_org_types'] or '[]'))
        values['healthcare_jsonld']=float(bool(types.intersection(spec['assumptions']['healthcare_types'])))
        values['canonical']=float(int(p['page.rendered_canonical_valid_http_count'] or 0)>0)
        values['temporal']=temporal(h,rendered_evidence,soup)
        webmcp=float(any(str(e.get('toolname','')).strip() for e in soup.xpath('//*[@toolname]')))
        values['protocol']=tri_or([*root_protocols,webmcp])
        extra.update(main_landmarks=main_count,nav_landmarks=nav_count,eligible_controls=control_n,
                     labeled_controls=labeled_n,control_label_fraction=proportion,webmcp_toolname=webmcp,
                     rendered_main_text_characters=len(rendered_evidence['main_text']))
        if http_evidence and document_key(h.get('url'))==document_key(b.get('url')) and rendered_evidence['main_tokens']>=50:
            denominator=len(rendered_evidence['main_text'])
            values['ssr_ratio']=min(1.,len(http_evidence['main_text'])/denominator) if denominator else None
        if b.get('initial_evidence') and rendered_evidence['main_tokens']>=50:
            initial=json.loads(archive(b['initial_evidence']));denominator=len(rendered_evidence['main_text'])
            extra['same_navigation_ssr_ratio']=min(1.,len(initial['main_text'])/denominator) if denominator else None
    elif o in root_records:
        values['protocol']=tri_or([*root_protocols,None])
    # Page-level vendor checks must describe the same observed final document.
    cf=page_raw.get(v['cloudflare.raw_result_file']);checks=flatten(cf) if cf else {}
    matched_cf=bool(cf and v['cloudflare.state']=='measured' and document_key(v['cloudflare.final_url'])==document_key(page_url))
    for key,check in [('link_header','linkHeaders'),('markdown','markdownNegotiation')]:
        c=checks.get(check) or {}
        urls=[(x.get('request') or {}).get('url') for x in c.get('evidence',[]) if x.get('action')=='fetch']
        aligned=not urls or any(document_key(u)==document_key(page_url) for u in urls)
        if matched_cf and aligned:values[key]=check_value(c,successful_page=True)
    functional=tri_and([values['access_http'],values['retrieval_allowed'],
                        None if values['ssr_ratio'] is None else float(values['ssr_ratio']>=.5)])
    alt_functional=tri_and([values['access_http'],tri_and([policies.get(x) for x in ['chatgpt-user','claude-user','perplexity-user']]),
                            None if values['ssr_ratio'] is None else float(values['ssr_ratio']>=.5)])
    rows.append(dict(page_id=p['page_id'],listed_url=p['listed_url'],effective_origin=o,
                     origin_source_file=record.get('source_file'),origin_source_kind=record.get('source_kind'),
                     origin_observation_time=record.get('observed_time'),llms_source_file=record.get('llms_source_file'),
                     llms_estimated_tokens=record.get('llms_estimated_tokens'),policy_class=policy_class,
                     all_retrieval_blocked=float(all(policies.get(x)==0 for x in RETRIEVAL)) if policies else None,
                     functional_accessibility=functional,functional_user_fetcher_sensitivity=alt_functional,
                     root_resource_alignment=bool(record),vendor_page_alignment=matched_cf,
                     **values,**extra))
    if len(rows)%100==0:print(json.dumps({'extracted_urls':len(rows)}),flush=True)
pd.DataFrame(rows).to_csv(OUT/'composite_measurements.csv',index=False)
pd.DataFrame(bot_rows).to_csv(OUT/'composite_bot_policies.csv',index=False)
dump('composite_evidence_manifest.json',dict(files=hashes,file_count=len(hashes),
     extractor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
     helper_sha256=hashlib.sha256((Path(__file__).parent/'composite_measures.py').read_bytes()).hexdigest(),
     generated_utc=datetime.now(timezone.utc).isoformat(),no_website_or_vendor_requests=True))
print(json.dumps(dict(urls=len(rows),origins=len(root_rows),evidence_files=len(hashes),
      observed_components={k:sum(x[k] is not None for x in rows) for k in WEIGHTS}),indent=2))

"""Freeze source frame and export an exact existing/new measurement catalogue."""
import csv
import argparse
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--source',default='/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_data/corrected_dataset')
SOURCE=Path(parser.parse_args().source).resolve()
def read(name):
    with (SOURCE/name).open(newline='') as f:return list(csv.DictReader(f))
h=read('hospitals.csv');w=read('websites.csv')
groups=defaultdict(list)
for r in h:
    if r['origin_id']:groups[r['origin_id']].append(r)
frame=[]
for r in sorted(w,key=lambda r:r['origin_id']):
    if r['origin_id'] not in groups:continue
    hospitals=groups[r['origin_id']]
    frame.append(dict(origin_id=r['origin_id'],website=r['website'].rstrip('/'),site_id=r['site_id'],
                      n_hospitals=len(hospitals),tiers=sorted({h['tier'] for h in hospitals}),
                      original_lh_outcome=r['lh_outcome'],original_cf_blocked=r['cf_scanner_blocked']=='True'))
assert len(frame)==690 and sum(x['n_hospitals'] for x in frame)==1361
(BASE/'config/frame.json').write_text(json.dumps(frame,indent=2))
# Sixteen sites stratified by tier, plus four deterministic old error/block cases.
pilot=[]
for tier in ['nci','academic','large_community','small_community']:
    choices=[r for r in frame if tier in r['tiers'] and r['origin_id'] not in pilot and r['original_lh_outcome']=='measured']
    choices.sort(key=lambda r:hashlib.sha256(('pilot-v1:'+r['origin_id']).encode()).hexdigest())
    pilot.extend(r['origin_id'] for r in choices[:4])
for label in ['error','edge_blocked']:
    choices=[r for r in frame if r['original_lh_outcome']==label and r['origin_id'] not in pilot]
    pilot.extend(r['origin_id'] for r in choices[:2])
(BASE/'config/pilot_ids.json').write_text(json.dumps(pilot,indent=2))
catalog=[]
def add(domain,variable,availability,definition,denominator,source,unit='website origin',interpretation='Observed technical signal; not task completion'):
    catalog.append(dict(domain=domain,variable=variable,availability=availability,exact_definition=definition,
                        denominator=denominator,source=source,unit=unit,interpretation=interpretation))
for var,definition in {
 'cf_scanner_blocked':'Original study flag, with cf_block_kind retained; not all agent clients are necessarily blocked',
 'edge_block_confirmed':'Original study repeat-confirmed composite, retain edge_block_tool and edge_block_cf_source',
 'robots_refuses_named_ai':'Original parsed whole-site refusal naming an AI-search or user-directed token',
 'robots_refuses_star_only':'Original whole-site refusal inherited only through wildcard user-agent',
 'robots_refuses_training_only':'Original restriction limited to training crawlers; separate from patient-facing restrictions',
 'robots_determinate':'Original study ability to parse or otherwise determine robots policy',
 'lh_challenge_passed':'Original worker challenge flag followed by final HTTP 200; distinguish from sustained denial',
}.items():add('Access and policy',var,'existing',definition,'All mapped origins; report indeterminate/missing separately','corrected_dataset/websites.csv')
for var,definition in {
 'cf_h1_robotsTxt':'Original usable robots.txt check', 'cf_h1_sitemap':'Original valid sitemap check',
 'cf_h1_linkHeaders':'Original qualifying Link header check','cf_h1_markdownNegotiation':'Original Markdown negotiation check',
}.items():add('Discovery and provenance',var,'existing',definition,'Original eligible origins; H1 aggregates within registrable domain','corrected_dataset/websites.csv')
for var,definition in {
 'cf_content_site_score':'Study-derived rounded pass/non-neutral fraction over its seven Content Site checks, times 100',
 'lh_agentic_fraction':'Study-derived pass fraction (score >=0.9), excluding n/a, informational, error, unableToCheck and WebMCP; CLS median',
 'lh_accessibility':'Original Lighthouse automated accessibility category score',
}.items():add('Reference summaries',var,'existing',definition,'Original nonmissing eligible results','corrected_dataset/websites.csv')
for audit in ['agent-accessibility-tree','link-name','button-name','label','heading-order','aria-roles','aria-required-children','aria-required-parent','aria-valid-attr-value','aria-hidden-focus','label-content-name-mismatch','cumulative-layout-shift']:
    add('Machine-readable structure','lighthouse:'+audit,'existing','Pinned Lighthouse audit; preserve pass/fail/n/a/error and original score; do not double-count summary and constituent audits','Applicable measured pages; failures and n/a separate','corrected_dataset/checks_long.csv.gz')
for audit in ['llms-txt','ard-schema','webmcp-registered-tools','webmcp-form-coverage','webmcp-schema-validity']:
    add('Optional agent conventions','lighthouse:'+audit,'existing','Original audit including missing/fetch-error/n/a status; absence is not proven inability to use site','Measured pages, explicitly separating presence and validity denominators','corrected_dataset/checks_long.csv.gz')
for profile in ['http','browser']:
    for v,d in {'status':'Final observed main-document HTTP status; null for no response','state':'measured, http_error, challenge_signature, non_html, extraction_error, network_error, or browser_error','url':'Final observed URL','duration_ms':'Elapsed milliseconds for client retrieval stage'}.items():
        add('Access and policy',profile+'.'+v,'new_scan',d,'All 690 directed targets','new site JSON: '+profile)
for v,d in {'browser.challenge_encountered':'Any main navigation status 401/403/429/503 or cf-mitigated challenge header; an encounter, not proven bot blocking','browser.challenge_resolved':'Challenge encountered but final browser state is measured'}.items():add('Access and policy',v,'new_scan',d,'All attempted browser targets','new site JSON')
for profile in ['http','browser']:
    add('Discovery and provenance',profile+'.last_modified_header','new_scan','Observed Last-Modified response header; not evidence of clinical content freshness','Responses with a header; absence reported separately','new site JSON: '+profile+'.headers')
    add('Access and policy',profile+'.x_robots_tag','new_scan','Observed X-Robots-Tag header; search indexing directives are not equivalent to denial of all agent access','Responses with a header; absence reported separately','new site JSON: '+profile+'.headers')
    for header in ['last_modified_header','x_robots_tag']:
        add('Discovery and provenance',profile+'.'+header+'_present','derived_new_scan','Nonempty observed header on a usable HTML observation; false means absent, null means unusable observation','Usable HTML observations for this client','derived from new response headers')
    add('Access and policy',profile+'_final_host_outside_frame_domain','derived_new_scan','Final HTTP(S) hostname is neither the original site_id nor a subdomain of it; an identity-review flag, not proof of a wrong site','Observations with a syntactically valid final HTTP(S) URL','derived from final URL and original registrable domain')
for p in ['http','initial','rendered']:
    meaning={'http':'Standalone HTTP response parsed offline','initial':'HTML payload of the final browser main navigation parsed offline','rendered':'Browser DOM four seconds after DOMContentLoaded or navigation timeout'}[p]
    add('Content exposure',p+'_main_tokens','new_scan',meaning+'; Unicode alphanumeric tokens in extracted main text','Usable HTML observations for this profile; missing on failures','metrics and compressed text evidence',unit='page observation')
for v,d in {
 'initial_html_token_coverage':'sum over tokens of min(count_initial, count_rendered) / rendered token count; lowercase Unicode alphanumeric tokenization; same browser navigation',
 'initial_to_rendered_token_ratio':'initial extracted token count / rendered extracted token count, not capped at 1',
 'http_to_rendered_token_coverage':'Multiset coverage of rendered tokens by separate HTTP response; transport/cookie/timing differences remain',
 'initial_html_link_coverage':'Distinct rendered visible HTTP anchor destinations also present in initial HTML / distinct rendered visible HTTP anchor destinations',
 'clients_same_final_url':'Whether HTTP and browser final URLs are identical; needed when interpreting cross-client coverage',
}.items():add('Content exposure',v,'new_scan',d,'Required usable pair; token measures require >=50 rendered tokens; link measure >=1 rendered destination','metrics')
for p in ['initial','rendered']:
    for measure in ['unnamed','generic_named']:
        add('Machine-readable structure',p+'_'+measure+'_http_anchor_fraction','derived_new_scan',f'{p}_{measure}_http_anchor_count / {p}_http_anchor_count','Usable observations with >=1 HTTP(S) anchor','derived from new DOM measurements')
for p in ['initial','rendered']:
    for v,d in {
      'http_anchor_count':'Number of a[href] resolving to HTTP(S); rendered view excludes hidden anchors',
      'unique_http_destinations':'Distinct resolved HTTP(S) anchor destinations',
      'unnamed_http_anchor_count':'HTTP anchors without a DOM-name proxy: aria-labelledby, aria-label, text, image alt, title in that order',
      'generic_named_http_anchor_count':'Names exactly matching fixed list: click here, here, read more, learn more, more, details, view more, see more, continue, next, previous, back, go, link',
      'repeated_name_multiple_destinations_count':'Distinct nonempty names shared by anchors pointing to more than one distinct destination; descriptive, not necessarily an error',
      'pdf_anchor_count':'Anchor href ends in .pdf, optionally followed by query or fragment; destination not fetched',
      'telephone_anchor_count':'Anchor href starts with tel:', 'email_anchor_count':'Anchor href starts with mailto:',
      'heading_count':'Number of h1-h6 elements, visible in rendered profile',
      'h1_count':'Number of h1 elements, visible in rendered profile',
      'empty_heading_count':'Heading elements with empty normalized text',
      'heading_level_jump_count':'Adjacent headings in DOM order jump upward numerically by >1, e.g. h2 to h4; not a conformance verdict',
    }.items():add('Machine-readable structure',p+'_'+v,'new_scan',d,'Usable HTML pages; fractions derived only with nonzero relevant element counts','metrics and links evidence')
    for v,d in {
      'jsonld_block_count':'script[type=application/ld+json] count; includes invalid JSON',
      'jsonld_parseable_count':'JSON-LD blocks that parse as JSON; not full vocabulary validation',
      'jsonld_invalid_count':'JSON-LD blocks that fail JSON.parse',
      'jsonld_schema_context_block_count':'Parseable blocks containing explicit http(s)://schema.org context',
      'schema_org_types':'Distinct @type names inside an explicit/inherited schema.org context, walking arrays and @graph',
      'medical_schema_object_count':'Objects typed Hospital, MedicalClinic, Physician, MedicalOrganization or MedicalBusiness in schema.org context',
      'medical_schema_name_count':'Medical objects with nonempty name',
      'medical_schema_telephone_count':'Medical objects with nonempty telephone',
      'medical_schema_address_count':'Medical objects with nonempty address',
      'medical_schema_name_telephone_address_count':'Medical objects exposing all three fields; does not verify accuracy or which hospital they describe',
      'schema_contactpoint_object_count':'Objects explicitly typed ContactPoint in schema.org context',
    }.items():add('Machine-readable structure',p+'_'+v,'new_scan',d,'Usable HTML pages; medical completeness conditional on >=1 medical object','offline metadata.py and archived HTML; collection-time values retained for traceability')
    for v,d in {
      'microdata_schema_scope_count':'itemscope elements with an explicit schema.org itemtype URI',
      'microdata_schema_types':'Distinct schema.org types in microdata itemtype attributes',
      'rdfa_schema_typed_element_count':'Elements with schema.org RDFa typeof resolved from a full URI, inherited vocab or declared prefix',
      'rdfa_schema_types':'Distinct resolved schema.org RDFa types',
      'schema_any_format_present':'Parseable JSON-LD with explicit schema.org context or type, a schema.org microdata scope, or a schema.org RDFa typed element',
    }.items():add('Machine-readable structure',p+'_'+v,'derived_new_scan',d,'Usable HTML pages; remote contexts are not fetched or guessed','offline metadata.py applied to archived initial HTML/rendered DOM')
    add('Discovery and provenance',p+'_language_present','derived_new_scan','Nonempty html lang attribute; false means absent, null means page unmeasurable','Usable HTML pages','derived from new markup extraction')
    for v,d in {
      'language':'html lang attribute, or null when absent',
      'canonical_count':'link elements whose rel token list contains canonical',
      'canonical_valid_http_count':'Canonical href values resolving syntactically to HTTP(S); not verified by visiting destination',
      'canonical_distinct_valid_count':'Number of distinct syntactically valid canonical targets; >1 is a conflicting-target signal',
      'canonical_cross_origin':'At least one canonical resolves outside observed page origin; descriptive only',
      'machine_date_evidence_count':'datePublished/dateModified in schema.org JSON-LD; fixed date meta names; time datetime attributes',
      'machine_date_iso_count':'Those dates parse as ISO date/date-time with a real calendar date',
      'machine_date_future_count':'ISO dates >24 hours after observation; not an accuracy judgment',
      'meta_robots_noindex':'robots/googlebot/bingbot meta content contains noindex or none',
      'meta_robots_nofollow':'robots/googlebot/bingbot meta content contains nofollow or none',
    }.items():add('Discovery and provenance',p+'_'+v,'new_scan',d,'Usable HTML pages; absent feature is a negative, inaccessible page is missing','metrics and date/canonical/meta evidence')
for v,d in {'navigation_depth_to_patient_tasks':'Requires task destination discovery; reserved for sequel','appointment_second_opinion_records_pathways':'Requires patient-task discovery; reserved for sequel','agent_task_success':'Requires actual agent trials and outcome criteria; reserved for sequel','clinical_accuracy_or_freshness':'Not inferred from dates, metadata or structured data'}.items():add('Outside Paper 1',v,'deferred',d,'Not applicable','not collected')
with (BASE/'measurement_catalogue.csv').open('w',newline='') as f:
    cw=csv.DictWriter(f,fieldnames=list(catalog[0]));cw.writeheader();cw.writerows(catalog)
(BASE/'measurement_catalogue.json').write_text(json.dumps(catalog,indent=2))
source_manifest={name:hashlib.sha256((SOURCE/name).read_bytes()).hexdigest() for name in ['websites.csv','hospitals.csv','checks_long.csv.gz','codebook.md','addendum.md']}
(BASE/'config/source_manifest.json').write_text(json.dumps(dict(prepared_utc=datetime.now(timezone.utc).isoformat(),source_directory=str(SOURCE),sha256=source_manifest),indent=2))
print(json.dumps({'active_origins':len(frame),'mapped_hospital_records':sum(x['n_hospitals'] for x in frame),'pilot_origins':len(pilot),'catalogue_rows':len(catalog)}))

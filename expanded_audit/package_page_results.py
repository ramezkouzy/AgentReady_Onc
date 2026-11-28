"""Allowlisted analytical package; excludes credentials and raw browsing bodies."""
import hashlib
import html
import json
import zipfile
from datetime import datetime,timezone
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parent;RUN=BASE/'runs/pages_full_v2'
VENDOR=ROOT/'outputs/page_vendor_results';OUT=ROOT/'outputs/listed_url_audit';OUT.mkdir(parents=True,exist_ok=True)
technical=json.loads((RUN/'summary.json').read_text());vendor=json.loads((VENDOR/'summary.json').read_text())
assert json.loads((RUN/'verification.json').read_text())['full_run_complete']
assert json.loads((VENDOR/'verification.json').read_text())['full_run_complete']
entries={}
for name in ['page_metrics.csv','program_links.csv','origin_policy.csv','homepage_reference.csv','page_data_dictionary.csv','page_component_summary.csv','program_strata.csv','destination_convergence.csv','target_review_flags.csv','summary.json','verification.json','manifest.json','protocol.json','source_manifest.json','frame.json','report.html']:
    entries['technical/'+name]=(RUN/name).read_bytes()
for name in ['page_vendor_metrics.csv','lighthouse_audits_long.csv','lighthouse_audit_summary.csv','cloudflare_checks_long.csv','cloudflare_page_checks.csv','cloudflare_origin_observations.csv','cloudflare_origin_latest.csv','vendor_source_provenance.csv','vendor_data_dictionary.csv','vendor_table_dictionary.csv','summary.json','verification.json','report.html']:
    entries['vendors/'+name]=(VENDOR/name).read_bytes()
entries['technical/program_page_audit.xlsx']=(ROOT/'outputs/pages_full_v2/program_page_audit.xlsx').read_bytes()
entries['vendors/lighthouse_cloudflare_results.xlsx']=(VENDOR/'lighthouse_cloudflare_results.xlsx').read_bytes()
entries['methods.md']=(BASE/'PAGE_AUDIT.md').read_bytes()
for name in ['summarize_pages.py','verify_pages.py','summarize_page_vendors.py','verify_page_vendors.py','plan_vendor_delta.py','prepare_pages.py','metadata.py','collect.mjs','target.mjs','extract.mjs','cloudflare.mjs','reconcile_cloudflare.mjs','build_page_workbook.mjs','build_vendor_workbook.mjs','package_page_results.py','measurement_catalogue.csv']:
    entries['code/expanded_audit/'+name]=(BASE/name).read_bytes()
for name in ['collect.mjs','child.mjs','package.json','package-lock.json']:
    entries['code/expanded_audit/lighthouse_runner/'+name]=(BASE/'lighthouse_runner'/name).read_bytes()
for tool,run_name in [('cloudflare','cloudflare_pages_delta_v6'),('lighthouse','lighthouse_pages_delta_v1')]:
    run=BASE/'runs'/run_name
    for name in ['manifest.json','frame.json']:
        entries['protocols/'+tool+'/'+name]=(run/name).read_bytes()
    for f in (run/'code').iterdir():
        if f.is_file():entries['protocols/'+tool+'/frozen_code/'+f.name]=f.read_bytes()
    for f in (run/'reuse_plan').iterdir():
        if f.is_file():entries['protocols/'+tool+'/reuse_plan/'+f.name]=f.read_bytes()
    if (run/'reconciliation/summary.json').exists():entries['protocols/'+tool+'/reconciliation_summary.json']=(run/'reconciliation/summary.json').read_bytes()
for number in range(1,6):
    run=BASE/'runs'/f'cloudflare_pages_delta_v{number}'
    for name in ['manifest.json','frame.json']:
        if (run/name).exists():entries[f'protocols/cloudflare/adopted_runs/v{number}/'+name]=(run/name).read_bytes()
    for f in (run/'code').glob('*'):
        if f.is_file():entries[f'protocols/cloudflare/adopted_runs/v{number}/code/'+f.name]=f.read_bytes()
index='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Listed-URL audit</title><style>body{font:16px system-ui;max-width:1050px;margin:40px auto;padding:0 24px;line-height:1.5;color:#24374b}table{border-collapse:collapse;width:100%}th,td{padding:8px;text-align:left;border-bottom:1px solid #dce2e8}th{background:#edf2f6}</style><h1>Listed-URL audit</h1>'''
index+=f'<p>The complete frame has {technical["targets"]:,} distinct listed strings, linked to {technical["program_records_with_listed_url"]:,} of {technical["program_records"]:,} program records. The technical scan has {technical["browser_states"].get("measured",0):,} measured browser observations. Listed URLs are not independently verified cancer-program landing pages.</p>'
index+='<p>Lighthouse and Cloudflare preserve existing exact submitted-URL observations and request only missing addresses. Hostname capitalization and an empty root slash are normalized; paths and queries remain distinct. The 1,198 valid listed strings represent 1,180 normalized submitted addresses. Eighteen equivalent spellings share their vendor observations.</p><h2>Reports and data</h2><ul><li><a href="technical/program_page_audit.xlsx">Technical results workbook</a></li><li><a href="vendors/lighthouse_cloudflare_results.xlsx">Lighthouse and Cloudflare workbook</a></li><li><a href="technical/report.html">Technical results and complete CSV exports</a></li><li><a href="vendors/report.html">Vendor results and complete per-audit/check exports</a></li><li><a href="methods.md">Methods and reproducible commands</a></li></ul>'
index+='<h2>Vendor outcomes by listed target</h2><table><tr><th>Tool</th><th>Outcome</th><th>Listed targets</th></tr>'
for tool in ['lighthouse','cloudflare']:
    for state,n in vendor[tool]['states'].items():index+='<tr><td>'+tool+'</td><td>'+html.escape(state)+'</td><td>'+f'{n:,}'+'</td></tr>'
index+='</table><p>Failed scans have missing measurements. Historical and current waves retain their collection dates and source hashes. Origin/domain checks remain separate from page-document checks; repeated report context does not create independent origin observations. New single attempts do not confirm persistent or AI-specific blocking. No patient-task trial or new composite readiness index was performed.</p><p>Raw browsing bodies and vendor reports remain at their source paths in the workspace/attached source volume, referenced by SHA-256. This package contains the analysis tables, workbooks, methods, frozen protocols and processing code.</p></html>'
entries['index.html']=index.encode()
secrets=json.loads((BASE/'config/cloudflare_credentials.json').read_text())
for name,b in entries.items():
    assert secrets['api_token'].encode() not in b and secrets['account_id'].encode() not in b,name
manifest={'generated_utc':datetime.now(timezone.utc).isoformat(),'files':{n:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sorted(entries.items())},'raw_reports_included':False,'credentials_included':False}
entries['package_manifest.json']=json.dumps(manifest,indent=2).encode()
dest=OUT/'listed_url_results.zip'
with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,b in entries.items():z.writestr(name,b)
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
    for name,b in entries.items():assert hashlib.sha256(z.read(name)).hexdigest()==hashlib.sha256(b).hexdigest()
(OUT/'package_manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps({'package':str(dest),'files':len(entries),'bytes':dest.stat().st_size,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'credentials_absent':True,'all_archive_entries_verified':True},indent=2))

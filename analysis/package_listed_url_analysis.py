"""Allowlisted results/input bundle with integrity hashes; excludes credentials and raw browsing bodies."""
import hashlib
import importlib.metadata
import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/analysis_2026_11_28'
INPUTS=OUT/'inputs'
PAGE=ROOT/'expanded_audit/runs/pages_full_v2'
VENDOR=ROOT/'outputs/page_vendor_results'
source=json.loads((PAGE/'source_manifest.json').read_text())
SOURCE=Path(source['source_directory'])
groups={
 'pages':(PAGE,['page_metrics.csv','program_links.csv','origin_policy.csv','homepage_reference.csv',
                'target_review_flags.csv','verification.json','summary.json','source_manifest.json']),
 'vendors':(VENDOR,['page_vendor_metrics.csv','cloudflare_checks_long.csv','cloudflare_origin_latest.csv',
                    'lighthouse_audits_long.csv','vendor_source_provenance.csv','verification.json']),
 'cohort':(SOURCE,['hospitals.csv','websites.csv','radar_benchmark.csv','codebook.md'])}
for folder,(base,names) in groups.items():
    (INPUTS/folder).mkdir(parents=True,exist_ok=True)
    for name in names:shutil.copyfile(base/name,INPUTS/folder/name)
shutil.copyfile(OUT/'supplied_study_plan.md',INPUTS/'supplied_study_plan.md')
if (OUT/'composite_measurements.csv').exists():
    (INPUTS/'composite').mkdir(exist_ok=True)
    for name in ['composite_measurements.csv','composite_scoring_spec.json','composite_evidence_manifest.json',
                 'composite_origin_features.csv','composite_bot_policies.csv']:
        shutil.copyfile(OUT/name,INPUTS/'composite'/name)
versions={name:importlib.metadata.version(name) for name in ['numpy','pandas','scipy','statsmodels','patsy','matplotlib','lxml','python-dateutil']}
requirements='\n'.join(f'{k}=={v}' for k,v in versions.items())+'\n'
(OUT/'requirements-analysis.txt').write_text(requirements)
guide='''UPDATED CoC/NCI LISTED-URL ANALYSIS — NOVEMBER 28, 2026

Start with analysis_report.html (self-contained) or updated_analysis.xlsx.
The figures are supplied as PNG and editable-text SVG files. CSV tables contain
full results; program_analysis_data.csv retains all 1,374 records. The added
four-domain exploratory composite is in composite_results.json and the Composite
workbook tabs. Vendor scores remain separate. The strict aggregate requires all
100 possible points observed; the qualified sensitivity prorates domains only
when each has at least 20/25 possible points observed. Unknowns are not zeros.
Scaling, semantic subweights and the estimated llms token ceiling were specified
after collection; see composite_scoring_spec.json and composite_variable_dictionary.csv.

The frame comprises 1,366 CoC records and 8 additional NCI-only records. The
1,204 listed addresses are not manually validated cancer-program landing pages.
Some vendor observations are historical exact-URL reuse. Failed scores stay
missing. See planned_endpoint_status.csv for departures from the supplied plan.

Reproduce after unzipping, from the folder containing analysis/ and inputs/:

  python3 -m pip install -r requirements-analysis.txt
  export ARO_INPUT_BUNDLE="$PWD/inputs"
  export ARO_ANALYSIS_OUT="$PWD/reproduced_results"
  python3 analysis/rerun_listed_urls.py
  python3 analysis/verify_listed_url_analysis.py
  cp inputs/composite/* "$ARO_ANALYSIS_OUT/"
  python3 analysis/analyze_composite.py
  ARO_VERIFY_ARCHIVES=0 python3 analysis/verify_composite_analysis.py
  python3 analysis/present_listed_url_analysis.py
  python3 analysis/present_composite.py

These scripts are offline and do not rerun website or vendor scans.
Python 3.10 was used. Bootstrap seed 20261128, 2,000 cluster replicates.
Numerical estimates reproduce with the pinned dependencies. Generation times,
file paths and figure metadata may vary; exact file-byte matching is not the
criterion for statistical reproducibility.

The optional workbook builder uses the Codex bundled @oai/artifact-tool runtime
(bundle 26.1123.11515), not an unpinned pip Excel writer:
  node expanded_audit/build_analysis_workbook.mjs
Set its node_modules link to the bundled dependency directory before running.
Its imported statistical estimates are static; editing the workbook does not
refit models or recalculate bootstrap intervals. The optional local HTML render
check uses Playwright Core and Google Chrome and blocks HTTP/HTTPS requests.

File definitions and exact model formulas are in analysis_report.html,
model_inventory.json and the scripts. model_samples.csv records complete cases,
exclusions, clusters and exploratory joint tier tests for every model. Model
coefficients, odds ratios, cluster CIs, p values and within-model BH q values are
in clustered_models.csv. No causal effects or clinical validation are claimed.

input_manifest.json records the original input paths and hashes. The inputs/
snapshot preserves the same public data tables for portable offline reruns.
Original archived HTML/full scanner reports remain in the study workspace and
are not needed for this statistical rerun from exported composite measurements.
The optional extract_composite_features.py reconstructs those measurements from
the original workspace archives and requires that original volume; it never
issues requests. composite_evidence_manifest.json records all 7,892 archived
input hashes checked in the workspace. Run test_composite_measures.py for the
robots, score-bound and missing-data regression checks. Their provenance paths and earlier
verification summaries are retained; the package does not include credentials,
cookies or raw browsing bodies. package_manifest.json hashes every zip entry
apart from itself. Raw vendor measurement validation preceded this rerun.

Source attribution: supplied corrected ACS CoC/NCI/CMS/RUCA cohort and original
study codebook; saved listed-URL technical audit; Lighthouse 13.6.0; Cloudflare
URL Scanner and archived Cloudflare Radar component rates. Cloudflare Radar
exports retain their original CC BY-NC 4.0 attribution and source paths in the
codebook. Radar is historical context, not an identical-pipeline sector cohort.
'''
(OUT/'READ_ME.txt').write_text(guide)
results=[p for p in OUT.iterdir() if p.suffix in ['.csv','.json','.xlsx','.html'] and
         p.name not in ['workbook_inputs.json','package_manifest.json']]
results += [p for p in OUT.glob('figure_*') if p.suffix in ['.png','.svg']]
results += [OUT/'READ_ME.txt',OUT/'requirements-analysis.txt']
files={p.name:p for p in results}
for p in INPUTS.rglob('*'):
    if p.is_file():files['inputs/'+str(p.relative_to(INPUTS))]=p
for p in [ROOT/'analysis'/name for name in ['rerun_listed_urls.py','present_listed_url_analysis.py',
           'verify_listed_url_analysis.py','package_listed_url_analysis.py','composite_measures.py',
           'extract_composite_features.py','analyze_composite.py','verify_composite_analysis.py',
           'present_composite.py','test_composite_measures.py']]:files['analysis/'+p.name]=p
for name in ['build_analysis_workbook.mjs','render_analysis_report.mjs']:
    files['expanded_audit/'+name]=ROOT/'expanded_audit'/name
manifest={name:dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
          for name,p in sorted(files.items())}
for name,p in files.items():
    if p.suffix in ['.csv','.json','.py','.mjs','.html','.txt','.md']:
        assert not re.search(rb'cfat_[A-Za-z0-9_-]{20,}',p.read_bytes()),f'Unexpected API-token pattern in {name}'
(OUT/'package_manifest.json').write_text(json.dumps(manifest,indent=2))
zip_path=OUT/'analysis_package.zip'
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,p in sorted(files.items()):z.write(p,name)
    z.write(OUT/'package_manifest.json','package_manifest.json')
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    for name,item in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==item['sha256']
print(json.dumps(dict(path=str(zip_path),entries=len(files)+1,bytes=zip_path.stat().st_size,
                      integrity='passed',credential_marker_check='passed'),indent=2))

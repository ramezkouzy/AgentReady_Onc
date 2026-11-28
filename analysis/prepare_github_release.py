"""Build an allowlisted, documented GitHub snapshot without changing study files."""
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'github_release/AgentReady_Onc'
LATEST = ROOT / 'outputs/analysis_2026_11_28'
SOURCE = Path('/Volumes/Kouzy/AnalysisAgentReady/agent_ready_oncology_data')
copied = {}


def copy(source, target):
    target = DEST / target
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    copied[str(target.relative_to(DEST))] = {
        'source_path': str(source),
        'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    }


for source in (ROOT / 'analysis').glob('*.py'):
    copy(source, Path('analysis') / source.name)
for source in (ROOT / 'expanded_audit').rglob('*'):
    rel = source.relative_to(ROOT / 'expanded_audit')
    if any(p in {'node_modules', '__pycache__', 'runs'} for p in rel.parts):
        continue
    if source.is_file() and source.suffix in {'.py', '.mjs', '.json', '.csv', '.md'}:
        if 'credentials' not in source.name and source.name != 'current_task_state.json':
            copy(source, Path('expanded_audit') / rel)
for source in (LATEST / 'inputs').rglob('*'):
    if source.is_file():
        copy(source, Path('data/inputs') / source.relative_to(LATEST / 'inputs'))
for source in SOURCE.rglob('*'):
    if source.is_file() and source.suffix in {'.csv', '.gz', '.parquet', '.json', '.md'}:
        copy(source, Path('data/source_exports') / source.relative_to(SOURCE))

for source in LATEST.iterdir():
    if not source.is_file():
        continue
    if source.suffix in {'.csv', '.json', '.xlsx', '.html'} and source.name not in {
        'package_manifest.json', 'workbook_inputs.json'}:
        copy(source, Path('results/2026-11-28') / source.name)
    elif source.name.startswith('figure_') and source.suffix in {'.png', '.svg'}:
        copy(source, Path('results/2026-11-28/figures') / source.name)
copy(LATEST / 'workbook_inputs.json', 'results/2026-11-28/workbook_inputs.json')
copy(LATEST / 'requirements-analysis.txt', 'requirements-analysis.txt')
copy(LATEST / 'supplied_study_plan.md', 'docs/supplied_study_plan.md')
copy(LATEST / 'READ_ME.txt', 'docs/original_package_readme.txt')

for folder in ['composite_gap_audit_2026_11_28', 'denominator_breakdown',
               'expanded_audit_full_v1', 'pages_full_v2', 'page_vendor_results']:
    for source in (ROOT / 'outputs' / folder).iterdir():
        if source.is_file() and source.suffix in {'.csv', '.json', '.xlsx', '.html', '.svg'}:
            if source.name == 'workbook_inputs.json':
                continue
            sub = 'gap_audit_2026-11-28' if folder.startswith('composite_gap') else 'supporting/' + folder
            copy(source, Path('results') / sub / source.name)
for source in (ROOT / 'expanded_audit/runs/pages_full_v2').iterdir():
    if source.is_file() and source.suffix in {'.csv', '.json', '.html'}:
        copy(source, Path('results/supporting/technical_pages') / source.name)
for source in (ROOT / 'expanded_audit/runs/full_v1').iterdir():
    if source.is_file() and source.suffix in {'.csv', '.json', '.html'}:
        copy(source, Path('results/supporting/homepage_audit') / source.name)
for name in ['analyze_raw.py', 'inspect_findings.py', 'review_linked.py']:
    copy(ROOT / name, Path('legacy') / name)
for name in ['summary.json', 'interpretation_checks.json', 'linked_review.json',
             'denominator_reconciliation.json', 'readiness_story.pdf', 'readiness_story.png']:
    copy(ROOT / 'analysis' / name, Path('legacy/results') / name)

readme = '''# AgentReady_Onc

Reproducible analysis of technical agent-readiness signals on oncology-program
websites. This snapshot contains the November 28, 2026 analysis, its inputs,
analysis and collection code, figures, workbooks, and the subsequent missing-data audit.

## Start here

- **Full report:** [analysis_report.html](results/2026-11-28/analysis_report.html) — download and open locally; it is self-contained.
- **Results workbook:** [updated_analysis.xlsx](results/2026-11-28/updated_analysis.xlsx).
- **URL-level scores:** [composite_url_scores.csv](results/2026-11-28/composite_url_scores.csv).
- **Program-level data:** [composite_program_scores.csv](results/2026-11-28/composite_program_scores.csv).
- **Variable definitions:** [composite dictionary](results/2026-11-28/composite_variable_dictionary.csv), [auxiliary dictionary](results/2026-11-28/composite_auxiliary_dictionary.csv), and [source codebook](data/source_exports/corrected_dataset/codebook.md).
- **Missing-variable ledger:** [missing_components_by_url.csv](results/gap_audit_2026-11-28/missing_components_by_url.csv).
- **Methods and reproduction:** [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## Snapshot at a glance

| Item | Coverage |
|---|---:|
| Program records | 1,374: 1,366 CoC plus 8 NCI-only |
| Distinct listed URL strings | 1,204 |
| Valid normalized submitted addresses | 1,180 |
| Usable listed-target Lighthouse scores | 925 |
| Fully determinate Cloudflare seven-check profiles | 620 |
| Strict exploratory composite scores | 332 |
| Coverage-qualified sensitivity scores | 436 |

The four-domain composite has 15 components and a 0–100 scale. Each domain
contributes 25 points. Its strict median is 51.8 (IQR 47.1–55.3), calculated only
among the 332 complete URLs. Unknown measurements are **not** coded zero.
Confirmed feature absence can score zero. The qualified score prorates each
domain only when at least 20/25 possible points are observed; it is a separate
sensitivity measure. Every URL retains lower and upper missing-data bounds.

The composite is an exploratory post-collection operationalization of the
[supplied plan](docs/supplied_study_plan.md); scaling, token ceiling and semantic
subweights are explicit assumptions in the
[scoring specification](results/2026-11-28/composite_scoring_spec.json).
Lighthouse, Cloudflare and component measures remain separately identifiable.
These are technical website observations, not validated clinical outcomes or
patient-task success measures. Listed URLs have not all been manually verified
as cancer-program landing pages. Historical exact-address vendor observations
were reused, with new collection limited to missing addresses.

## Repository layout

```text
analysis/                  Statistical analysis, scoring, presentation and checks
expanded_audit/            HTTP/browser, Lighthouse and Cloudflare collection code
  config/                  Frozen target frames and collection protocols
  tests/                   Extraction and target-validation checks
data/
  inputs/                  Frozen inputs for the portable offline analysis
  source_exports/          Supplied original and corrected study exports
results/
  2026-11-28/               Final analysis tables, report, workbook and figures
  gap_audit_2026-11-28/     Missingness and unvalidated archive-recovery candidates
  supporting/              Denominator, technical-page, homepage and vendor exports
docs/                      Reproduction, data provenance and supplied study plan
scripts/                   Offline runner and snapshot integrity check
legacy/                    Earlier exploratory reviews, retained for history
manifest.json              SHA-256 and byte count for each included file
```

## Reproduce without new scans

Python 3.10 was used for the archived analysis. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python scripts/verify_package.py
python scripts/reproduce.py
```

The runner writes to `reproduced_results/`, leaving the frozen results untouched.
It uses only `data/inputs/`; no website, Lighthouse or Cloudflare request is made.
Figures and HTML are regenerated; the supplied workbook remains the frozen
delivery artifact. See [reproduction details](docs/REPRODUCIBILITY.md) for the
optional workbook runtime and archive-dependent scripts.

## Missing data and recovery status

The strict score requires all 15 components. There are 872 incomplete URLs;
157 miss only one component. Of the incomplete URLs, 437 already have all core
HTTP/browser measurements and need only resource/header evidence. The HTTP
collector did not retain the Link header, and newer Lighthouse reports do not
retain sufficient `llms.txt` status/body evidence to resolve that component.
Some other gaps reflect transport, denied resource checks, final-URL mismatches,
or the minimum rendered-text threshold. See the
[component counts](results/gap_audit_2026-11-28/missing_component_summary.csv)
and [reasons](results/gap_audit_2026-11-28/missing_reasons.csv).

Saved archives contain candidates that could complete 48 more URLs (380 total).
These have **not** been applied: source/timing and document alignment require
validation. Candidate recovery is separate from the frozen published-analysis
snapshot; there was no new collection during the gap audit or repository packaging.

## Data provenance and access

This is a private research snapshot. Source attribution and reuse conditions
remain in the supplied codebooks; no blanket open-source or open-data license
is assigned here. Cloudflare Radar exports retain their CC BY-NC 4.0 attribution.
See [docs/DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md).

The repository contains all exported analytical inputs and results, including
the supplied original and corrected cohort exports. API credentials, dependency
caches, full raw browser/vendor captures, cookies/session material, temporary
logs, duplicate ZIP bundles and workbook inspection dumps stay in the original
workspace. Raw evidence hashes and source paths are retained for traceability;
the full raw archives are not required to reproduce scores and models from the
exported measurements. The manifest documents the snapshot boundary.
'''

repro = '''# Reproduction and code guide

## Portable statistical rerun

`python scripts/reproduce.py` runs the following offline sequence using the
pinned Python dependencies, seed 20261128 and 2,000 cluster-bootstrap replicates:

1. `analysis/rerun_listed_urls.py`: source joins, vendor/component summaries,
   correlations, clustered OLS and binomial models, sensitivity analyses.
2. `analysis/verify_listed_url_analysis.py`: independent matrix checks of the
   14 base models, cluster covariance matrices, correlations and input hashes.
3. Copy frozen `data/inputs/composite/` measurements and provenance into the new
   output folder; no extraction or collection is invoked.
4. `analysis/analyze_composite.py`: four-domain scoring, bounds, qualified
   sensitivity, functional accessibility, archetypes, associations and four models.
5. `analysis/verify_composite_analysis.py` with `ARO_VERIFY_ARCHIVES=0`: score
   arithmetic, bounds, cluster covariance matrices, GLM score equations and
   conditional GLS checks of the random-intercept model. The portable run cannot
   verify raw files absent from this repository; original raw verification is archived.
6. `analysis/present_listed_url_analysis.py` then `analysis/present_composite.py`:
   figures, self-contained HTML report and workbook input JSON.

Set a different output with `python scripts/reproduce.py --out /path/to/new/folder`.
An existing output folder is rejected to protect frozen results. Original
absolute provenance paths in the input tables are metadata, not dependencies of
the portable statistical rerun. Generated manifests record the new input paths.
Numerical estimates should reproduce; timestamps, paths and figure bytes can differ.

## Checks

```sh
python scripts/verify_package.py
python analysis/test_composite_measures.py
node --test expanded_audit/tests/extract.test.mjs expanded_audit/tests/target.test.mjs
python -m unittest discover -s expanded_audit/tests -p 'test_*.py'
```

The package check uses only the Python standard library. Archived validation
results are in `results/2026-11-28/*verification*.json` and
`*reproduction_check.json`; these describe the original run, not an automatic
claim that a new environment has passed all checks.

## Collection and archive-dependent processing

`expanded_audit/README.md` and `expanded_audit/PAGE_AUDIT.md` describe the
historical collection phases. Their statements that no new composite existed
refer to that earlier phase; the November 28 composite is documented in the root
README and final report. Collection scripts are retained for provenance and are
not called by the offline runner. Frozen config includes original local paths;
collection elsewhere requires deliberate path/browser configuration.

`analysis/extract_composite_features.py` and `analysis/audit_composite_gaps.py`
read raw HTML, scanner and worker evidence from the original workspace and
external study volume. Those raw captures are not in this repository. The latter
script produced a separate candidate audit and did not change scored inputs.
`analysis/build_denominator_breakdown.py`, the original package builders and
`legacy/` scripts likewise retain their original workspace assumptions.
`analysis/prepare_github_release.py` is the allowlisted workspace export recipe,
not part of a cloned-repository rerun.

## Optional workbook generation

`expanded_audit/build_analysis_workbook.mjs` uses the Codex bundled
`@oai/artifact-tool` runtime (bundle 26.1123.11515). It is not a generally
available pip dependency. The frozen XLSX file is included; ordinary statistical
reproduction does not need that runtime. Workbook estimates are static exports;
editing cells does not refit models or bootstrap intervals.

## Interpretation

Programs sharing a website inherit observations. Models account for supplied
clusters; a random-intercept sensitivity uses matching mapped registrable domains.
This snapshot does not establish institutional intent, clinical information
accuracy, accessibility conformance, or commercial-agent task success. RUCC/SVI,
an identical-pipeline external sector benchmark, and an independently labeled
manual-validation sample were not collected. Planned versus achieved endpoints
are listed in `results/2026-11-28/planned_endpoint_status.csv`.
'''

provenance = '''# Data provenance and snapshot boundary

## Included data

- `data/inputs/cohort/`: frozen corrected hospital/program, website, Radar and
  codebook inputs used by the portable analysis.
- `data/inputs/pages/`: completed 1,204-target technical exports, 1,374 program
  links, origin policy, historical homepage context, review flags and verification.
- `data/inputs/vendors/`: selected page-vendor metrics, individual audit/check
  exports, source provenance and verification.
- `data/inputs/composite/`: the 1,204-row feature matrix, origin measurements,
  bot-policy table, scoring specification and raw-evidence hash manifest.
- `data/source_exports/study_dataset/` and `corrected_dataset/`: supplied study
  tables, long checks in compressed CSV and Parquet, reliability pairs, original
  manifests/codebooks and the corrected-data addendum. These retain their own
  schema and analysis conventions; use `data/inputs/` for the November 28 rerun.
- `results/`: final analyses and supporting workbooks/exports. Prior pilot and
  temporary debugging files are not alternative primary results.

Original absolute source paths are retained as provenance. `manifest.json`
hashes included file bytes. `snapshot_sources.json` links copied files to their
original paths and hashes. Original source manifests refer to raw archives that
remain outside this GitHub snapshot; their hashes have not been replaced with
claims that those archives were uploaded.

## Reuse conditions retained from the supplied codebook

The supplied codebook states that publication of ACS-derived columns depends on
the scope confirmed by ACS, and that openly licensed publication of Cloudflare
per-website/per-check results awaits Cloudflare permission. This private upload
does not document or imply either permission. No blanket license is applied.
Cloudflare Radar data retain CC BY-NC 4.0, noncommercial use with attribution to
Cloudflare Radar. CMS/NCI/USDA-derived source attributions and the study's own
measurement definitions remain in the codebooks.

## Material excluded from the upload

API tokens/account configuration; full raw HTML, HAR, screenshots, worker and
scanner reports that may contain transient session data; dependency/cache
directories; temporary logs; workbook `.inspect.ndjson` dumps; duplicate ZIP
deliveries and intermediate pre-composite snapshots. The earlier 68 MB
`analysis/selected_fields.json` raw-report extraction is also excluded. Its
summary results and review code are retained under `legacy/`.

No patient-level clinical data were collected in this website audit. Listed
addresses and institutional attributes remain source data, including malformed
entries; failed/invalid targets remain in the denominator.
'''

for name, content in [('README.md', readme), ('docs/REPRODUCIBILITY.md', repro),
                      ('docs/DATA_PROVENANCE.md', provenance)]:
    p = DEST / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)

(DEST / '.gitignore').write_text('''# Credentials and local dependencies
.env
.env.*
*credentials*.json
*.pem
*.key
.venv/
node_modules/
__pycache__/
*.pyc
.DS_Store
# New local runs and render/inspection artifacts
reproduced_results/
expanded_audit/runs/
*.inspect.ndjson
*.log
''')
(DEST / 'snapshot_sources.json').write_text(json.dumps(copied, indent=2) + '\n')
print(json.dumps({'destination': str(DEST), 'copied_files': len(copied)}, indent=2))

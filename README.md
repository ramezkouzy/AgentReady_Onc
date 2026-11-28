# AgentReady_Onc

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

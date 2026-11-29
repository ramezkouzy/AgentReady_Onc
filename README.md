# AgentReady_Onc

Reproducible research on technical agent-readiness signals in oncology-program websites. The latest analysis completes archive recovery and targeted missing-variable checks. Original results remain frozen for comparison.

## Start here

- [Latest self-contained report](results/2026-11-28-recovered/analysis_report.html) — download and open locally.
- [Results workbook](results/2026-11-28-recovered/updated_analysis.xlsx).
- [URL scores](results/2026-11-28-recovered/composite_url_scores.csv) and [program scores](results/2026-11-28-recovered/composite_program_scores.csv).
- [Component definitions](results/2026-11-28-recovered/composite_variable_dictionary.csv) and [scoring specification](results/2026-11-28-recovered/composite_scoring_spec.json).
- [Every component's provenance](data/recovery/component_provenance.csv), [remaining gaps](data/recovery/unresolved_components.csv), and [URL recovery status](data/recovery/url_recovery_status.csv).
- [Recovery methods, decisions and limitations](docs/RECOVERY_METHODS.md), [reproduction guide](docs/REPRODUCIBILITY.md), and [data provenance](docs/DATA_PROVENANCE.md).
- [Original delivered analysis](results/2026-11-28/analysis_report.html) and [original gap audit](results/gap_audit_2026-11-28/).

## External comparator extension

The [52-portal comparator report](results/comparators-2026-11-28/comparator_report.html)
adds 12 oncology-reference, 20 banking/consumer-finance and 20 consumer/travel/retail
portals. [Fixed URLs and protocol](data/comparators/2026-11-28/analysis_plan.json),
[core-client outcomes](results/comparators-2026-11-28/core_client_summary.csv),
[resource signals](results/comparators-2026-11-28/component_comparison_summary.csv)
and [methods](docs/COMPARATOR_METHODS.md) are separate from the original oncology
scores. All 52 core visits and 825 finite resource jobs finished. No oncology
Lighthouse or Cloudflare scan was repeated.

Banking was not universally restrictive to this frozen client: 19/20 portals
provided interpretable raw HTML and 19/20 interpretable browser HTML. Observed
raw restriction proxies were 2/12 reference, 1/20 banking and 5/20 consumer
portals; browser restriction proxies were 0/12, 0/20 and 3/20. These are selected
panels, not population estimates or causal effects of regulation. Curated active
portals and registry-listed oncology addresses differ in selection and potential
URL staleness.

Across comparators, Markdown negotiation and useful Link headers had zero
positives among 33 determinate cases each, with 19 unknown each. llms.txt met the
frozen size rule in 6/50 determinate cases; the protocol panel had one positive
among 33 determinate cases (Airbnb OAuth discovery), with 19 unknown. Discovery
metadata does not establish functional authenticated operations. The proposed
consumer upper benchmark did not uniformly exhibit these conventions.

Core collector bytes, protocol, Chrome, Node and User-Agent exactly matched the
original oncology run. Historical oncology resource/composite results remain
mixed-source and mixed-date; they are contextual comparisons. The direct-only
sensitivity is separately labeled and selected by prior missingness. No original
oncology score was changed. Reproduce the extension with
`python scripts/reproduce_comparators.py`.

## Coverage and interpretation

| Measure | Original | Archive supplement | Completed supplement |
|---|---:|---:|---:|
| Complete 15-component composite | 332 | 384 | **636** |
| Coverage-qualified composite sensitivity | 436 | — | **693** |
| Incomplete listed addresses | 872 | 820 | **568** |

The frame retains 1,204 listed strings, representing 1,180 valid normalized requested addresses and six invalid/non-web strings. There are 1,374 program records: 1,366 CoC and eight NCI-only. Equivalent strings and shared websites remain identifiable; they are not independent hospitals in URL summaries.

The supplemented strict composite median is **52.05/100**, IQR **47.06–56.64**, with a cluster-bootstrap median interval of **51.56–53.06**, among 636 complete addresses. This is a selected complete-case sample, not an estimate for all oncology programs. All 332 originally complete scores are unchanged after recovery. Another 304 addresses became complete. Original Lighthouse (925 usable scores) and Cloudflare (620 determinate seven-check profiles) results were preserved. **Zero Lighthouse or Cloudflare scans were repeated.**

The composite retains 15 components, four 25-point domains and the original weights. Unknowns remain unknown; confirmed absence can score zero. Every address has missing-data bounds. The qualified sensitivity requires at least 20/25 observed possible points in each domain and prorates within domains.

The supplement combines November 18–28 evidence from archives and a later direct study-client wave. Increasing coverage does not demonstrate website improvement. Different observing clients, dates and complete-case selection remain limitations. A narrower healthcare JSON-LD definition and other construction/source sensitivities are reported. The index is exploratory and was operationalized after collection; it is not a validated clinical or agent-task outcome.

## What was completed

Saved evidence was validated before new checks. Only missing components received bounded direct GETs or passive browser observations. Every valid planned job has an archived result. Remaining gaps are classified as transport/server failures, access restrictions, document-scope mismatches, invalid targets, definition/quality exclusions, or inconclusive representations. No missing values were filled by assumption.

Two documented coding corrections affect 54 baseline cells: 13 denied-Markdown negatives were made unknown unless independently resolved; 41 temporal false negatives were corrected using measured browser Last-Modified headers already saved. The [amendment](data/recovery/measurement_amendment_01.json) distinguishes these post-collection changes from the [frozen collection protocol](data/recovery/targeted_protocol.json). A [collection incident](data/recovery/resource_plan_incident.json) records a malformed-hostname interruption and resumption without repeating finished jobs.

## Repository layout

```text
analysis/                         Analysis, scoring, extraction, presentation, checks
expanded_audit/                   Historical and targeted collection code
  config/                         Frozen frames and protocols; no credentials
data/inputs/                      Original portable statistical inputs
data/recovery/                    Recovered features, provenance, gaps, protocols
  collection_manifests/           Job counts, fingerprints, software and timestamps
data/source_exports/              Original and corrected supplied cohort exports
results/2026-11-28-recovered/      Latest report, workbook, tables and figures
results/2026-11-28/                Preserved original analysis
results/gap_audit_2026-11-28/      Preserved preliminary missingness audit
results/supporting/               Technical-page, origin and vendor exports
docs/                            Methods, provenance, validation and study plan
scripts/                         Offline reproduction and package verification
legacy/                          Earlier exploratory work
manifest.json                    Included-file SHA-256 hashes and sizes
snapshot_sources.json            Workspace-to-repository export provenance
```

## Reproduce offline

Python 3.10 and the pinned dependencies were used. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python scripts/verify_package.py
python scripts/reproduce_recovered.py
```

The runner regenerates scores, all statistical models, sensitivity analyses, figures and HTML in a new output directory and compares 18 substantive tables to the frozen supplement at tolerance 1e-10. It makes no website or scanner requests. `scripts/reproduce.py` reproduces the preserved original analysis. The XLSX is a static delivery artifact; its optional bundled authoring runtime is described in the reproduction guide.

## Data boundary

This private research repository contains exported analysis inputs/results, code, per-cell decisions, endpoint decision details, redacted transport records, collection manifests, protocols and hashes. Raw HTML/DOM, full vendor/worker captures and session material remain in the original workspace/external study archive. Original absolute paths are provenance metadata, not dependencies of the portable statistical runner. Raw measurement extraction requires those original archives; statistical reproduction does not. Credentials, dependency caches, temporary logs and duplicate ZIPs are excluded.

No blanket open-data or software license is assigned. Supplied source reuse terms and Cloudflare Radar attribution remain in [data provenance](docs/DATA_PROVENANCE.md). Independent manual validation and RUCC/SVI remain unestimated. The comparator extension above is a purpose-selected 52-portal supplement, not the originally proposed matched or probability-sampled external benchmark.

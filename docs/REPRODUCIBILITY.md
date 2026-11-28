# Reproduction and code guide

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

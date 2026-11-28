UPDATED CoC/NCI LISTED-URL ANALYSIS — NOVEMBER 28, 2026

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

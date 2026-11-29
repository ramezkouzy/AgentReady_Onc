# Data provenance and snapshot boundary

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


## Completed recovery supplement

The latest snapshot is in `results/2026-11-28-recovered/`; original results are
preserved in `results/2026-11-28/`. `data/recovery/` contains measured features,
all cell decisions, source hashes/timestamps, unresolved reasons, finite job
schedules, protocols, post-collection amendments and collection manifests.
Direct transport records are redacted to first-line errors and safe headers;
raw HTML/DOM, cookies/session material and full vendor/worker reports remain
local. Original-record SHA-256 hashes describe original bytes, not the
redacted exported serialization. The repository manifest hashes exported bytes.

No new Lighthouse/Cloudflare scans were submitted. Vendor scores remain frozen;
only missing composite components received archive recovery or targeted direct
checks. Statistical reproduction uses measured exports; reconstructing original
measurements from raw responses requires the original archive tree.

## External comparator extension

`data/comparators/2026-11-28/` and `results/comparators-2026-11-28/` contain the
52-portal comparator extension. Collection occurred November 29 UTC, November 28
locally. Every planned core/resource job has a saved record. No original oncology
scan or score input was replaced. Selection and source-mode limitations are in
[comparator methods](COMPARATOR_METHODS.md).

Measured inputs, 780 cell decisions, endpoint validation details, redacted
transport records, exact client manifests and source hashes are included. Raw
HTML/DOM/session captures remain local under the existing boundary. Public OAuth
discovery metadata is preserved with its source hash; authentication and token
exchange were not performed. Statistical reproduction uses measured exports.

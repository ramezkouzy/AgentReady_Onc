# Expanded oncology website technical audit

This code implements an exploratory technical extension to the supplied oncology website study. It preserves the original dataset and does not run patient-task discovery or LLM agents.

The subsequent [listed-URL page audit](PAGE_AUDIT.md) measures all 1,204 distinct
listed URLs with paths retained. Its page results, origin-level policy and prior
homepage references are separate tables. The homepage protocol below remains
the description of the earlier 690-origin run.

## Measurement specification

`measurement_catalogue.csv` and `measurement_catalogue.json` specify each measurement, domain, existing-versus-new status, exact definition, denominator, source, unit, and interpretation. `config/protocol.json` pins the collection and extraction rules. `config/source_manifest.json` hashes the supplied source files. The frame is 690 active origins from the corrected mapping, representing 1,361 hospital/program records; 13 of the 1,374 records have no mapped origin.

The four domains are access and policy, content exposure, machine-readable structure, and discovery and provenance. The original Lighthouse audits and Cloudflare measures remain separately identifiable. Optional agent conventions are not treated as necessary capabilities. No new aggregate index or passing threshold is constructed.

## Collection

Each target receives a direct HTTP GET and, at least two seconds later, a passive visit in a fresh Chromium context. Both clients use the same self-identifying study User-Agent. The collector neither impersonates a vendor bot nor uses a logged-in profile. It does not click links, type, discover task destinations, or submit patient forms. Ordinary browser-initiated resource and challenge requests are allowed; streaming media and unsupported/nonpublic URLs are blocked. Up to four origins run concurrently.

Three content representations are retained: the standalone HTTP response, the final browser main-document HTML payload, and the browser DOM after a fixed four-second rendering wait. Only the latter two are from the same navigation. Standalone HTTP/browser differences can also reflect transport, cookies, timing, or changed destinations and are not attributed solely to JavaScript.

The extraction function uses the longest substantive main/role=main/article region, falling back to body. It excludes navigation, header, footer, aside, scripts, styles, templates and hidden/ARIA-hidden content. This is a documented extraction heuristic, not human-validated main-content identification. Initial HTML cannot apply external CSS. Preserved evidence allows later reanalysis.

Text and link measurements cover the top document's light DOM. They do not inspect iframe documents or closed shadow trees. Structured markup is reprocessed offline from archived HTML using `metadata.py`, resolving explicit schema.org contexts, prefix aliases and full type URIs. Microdata and RDFa are included separately. Unrecognized remote JSON-LD contexts are not fetched or guessed. Exported structured-data fields use this versioned offline parser; collection-time extraction values remain in the original site JSON for traceability.

Token coverage uses multiset overlap, so repeated words cannot inflate overlap as they could with a set-based measure. The denominator is rendered main-text tokens, and coverage is unavailable below 50 tokens. Missing coverage is not zero. Canonical URLs are assessed syntactically, not followed. JSON-LD is tested for JSON parseability and explicit schema.org contexts/types, not full vocabulary conformance. Date presence does not establish freshness. Link names are DOM proxies, not the complete accessible-name computation performed by Lighthouse.

HTTP errors, browser errors, and challenge signatures retain evidence but do not receive false-negative feature values. A challenge encounter is distinct from final denial. One new-wave refusal is not a confirmed repeat block. The code does not infer hospital intent or the behavior of all AI agents. No interior-page crawl or navigation-depth outcome is included.

## Reproduce

Dependencies: Python 3 standard library; Node.js; Playwright Core; installed Google Chrome. This workspace links `node_modules` to the bundled runtime. Set `chrome_executable` if reproducing elsewhere.

```sh
python3 expanded_audit/prepare.py
node --test expanded_audit/tests/extract.test.mjs
python3 -m unittest discover -s expanded_audit/tests -p 'test_*.py'
node expanded_audit/collect.mjs --out expanded_audit/runs/pilot --ids expanded_audit/config/pilot_ids.json --screenshots
node expanded_audit/collect.mjs --out expanded_audit/runs/full
python3 expanded_audit/summarize.py expanded_audit/runs/full
python3 expanded_audit/verify.py expanded_audit/runs/full
```

Run these commands from the workspace root. For a different source location, use `python3 expanded_audit/prepare.py --source /path/to/corrected_dataset`. To create the optional workbook, use `node expanded_audit/build_workbook.mjs expanded_audit/runs/full` with the bundled `@oai/artifact-tool` library. `plot.py` uses matplotlib for the optional PNG/SVG research figure; the collector, catalogue and CSV exports do not depend on either optional authoring library.

The collector resumes only records with exactly matching code/protocol fingerprints. Changing the extractor or protocol requires a new run directory. Completed site records are written atomically. A failure or interruption does not overwrite the supplied data. `summarize.py` can compile partial runs and explicitly reports unattempted targets.

## Outputs

- `website_metrics.csv`: all 690 origins, with `new.` fields and separately prefixed `existing.` study results.
- `hospital_metrics.csv`: all 1,374 hospital/program records linked by origin, retaining existing cluster identifiers and covariates. Thirteen unmapped records are explicit.
- `data_dictionary.csv`: every exported column, including auxiliary observation metadata and original study fields. The separate measurement catalogue identifies the planned analytical measures.
- `target_identity_flags.csv`: cross-domain browser redirects for target quality review. These include legitimate rebranding and stale or unrelated destinations. They are retained in the all-target summaries, not automatically excluded. HTML measurement success does not establish hospital identity, and same-domain unrelated content can escape this flag. Resolve mapping quality before treating these exploratory summaries as publication estimates.
- `component_summary.csv`: variable-specific denominators, positive counts, and numeric summaries. A positive count is a feature count greater than zero, not a universal pass grade.
- `hospital_strata.csv`: descriptive hospital-weighted results by tier, rurality and safety-net status. Shared website measurements are inherited; these are not independent-observation significance tests.
- `existing_audit_inventory.csv`: status counts for the original pinned Lighthouse audits at the study's retained base attempts.
- `report.html` and `summary.json`: readable and machine-readable run summaries.
- `sites/` and `evidence/`: timestamps, selected response headers, navigation chains, exceptions, hashed gzip HTML and extraction evidence, plus pilot/failure screenshots. Cookies and credentials are not exported.

Pilot runs are engineering development records, not a human-validation sample. Only the final frozen collector run should be used for new-wave prevalence estimates. The extension was chosen after the original study results and must be described as exploratory, with its own collection dates and versions.

Collection protocol 1.0.1 was fixed before the full run. Offline metadata parsing and its tests were refined during collection, then applied uniformly to all archived observations without additional requests. The final catalogue, processing scripts and their hashes are saved beside the collection-code snapshot. Neither this extension nor its descriptive coverage bins were preregistered. No scoring weights were selected.

## Method sources

- Original study definitions: supplied corrected dataset codebook.
- DiscoverCX public methods: https://www.discovercx.com/research/agent-readiness-index . Inspiration for content exposure and provenance measures; this does not replicate or validate its score.
- Lighthouse agentic category: https://developer.chrome.com/docs/lighthouse/agentic-browsing/scoring . Existing experimental audit signals are retained separately.
- Schema.org: https://schema.org/MedicalOrganization and https://schema.org/ContactPoint . Explicit type detection and field presence do not establish clinical accuracy.
- Playwright API: https://playwright.dev/docs/library . Browser and request client are pinned in each run manifest.

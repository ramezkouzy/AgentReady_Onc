# Listed-URL page audit

The prior audit measured 690 corrected origins at their roots. This extension
measures every distinct nonempty `listed_url` in the supplied hospital/program
file, retaining paths, queries, case, schemes and fragments in the target frame.
Exact repeated listed URLs are requested once and linked to every program using
that URL. Different listed strings remain separate even when browsers converge
on the same final document. There are 1,204 listed targets for 1,367 of the 1,374
program records. Seven records have no listed URL. Six listed targets lack a
corrected domain mapping; they are still included.

Six malformed or embedded-credential entries are retained as `invalid_url`
observations without requests. One-word and stale hostnames that are syntactically
valid are attempted and retain their actual network outcomes. No stale address
is silently replaced with its corrected homepage. Source lists include general
hospital roots and unrelated service URLs as well as cancer-care subpages. This
is therefore a **listed-URL audit**, not 1,204 verified cancer-program landing
pages. The original source files are not changed.

## Separate tables and units

| Table | Unit | Purpose |
|---|---|---|
| `page_metrics.csv` | Distinct listed URL | New passive HTTP/browser observations and page features only |
| `program_links.csv` | Hospital/program record | Links `page_id` to a separately supplied `domain_origin_id` and cluster; retains all 1,374 records |
| `origin_policy.csv` | Corrected origin | Historical robots/discovery context at 690 origins across 668 registrable domains; not path-specific permission |
| `homepage_reference.csv` | Corrected origin homepage | Unchanged copy of the earlier 690-origin audit, including original Lighthouse and Cloudflare scores |

Joining is explicit: `program_links.page_id` → `page_metrics.page_id`, and
`program_links.domain_origin_id` → `origin_policy.domain_origin_id` or
`homepage_reference.origin_id`. No homepage score is assigned to a listed page.
Hospital-weighted descriptions inherit only the exact listed-URL observation,
retain cluster identifiers, and are not independent-observation significance
tests. Domain-level results remain historical context from another collection
wave. Registrable-domain equality is not proof of common ownership or content.

## Collection and measurement

Protocol 1.1.1 retains the technical extraction definitions in
`measurement_catalogue.csv`, changing the unit from homepage to listed URL.
`page_data_dictionary.csv` documents every exported page field. Eight targets run
globally; requested hostnames and corrected mapped registrable domains are
serialized, with a two-second minimum gap between targets and between the HTTP
and browser clients. The self-identifying User-Agent appends
`AgentReadyOncologyResearch/1.1.1`. Normal browser resources and automatic website
challenge requests are allowed. The collector does not click, enter information,
submit forms, log in, follow discovered task links, or bypass CAPTCHAs.

Each eligible URL receives a standalone HTTP GET and a fresh Chromium visit.
Initial browser response HTML and the rendered DOM are captured from the same
navigation, with the same four-second rendering wait, timeouts, byte limits and
extraction rules as the homepage audit. The reused extractor does not perform
task discovery. It records text-token exposure, visible link-name proxies,
headings, canonical URLs, dates, language, robots meta tags, and structured data.
The same versioned offline metadata parser handles JSON-LD, microdata and RDFa.
Response-level headers are page observations. Errors/challenges remain missing
for feature prevalence, not false-negative site features. A refusal under the
study User-Agent does not establish refusal of any particular commercial agent.

`destination_convergence.csv` describes multiple targets reaching the same final
document URL (fragment removed, query retained). It does not remove those targets
from the main analysis. `target_review_flags.csv` identifies malformed entries,
cross-domain destinations and nonroot paths ending at roots. Legitimate rebrands
also trigger flags. Same-domain unrelated or soft-404 content may escape these
flags. HTTP 200 alone does not establish a correct hospital or cancer-care page.

The technical extractor is supplemented by Lighthouse and Cloudflare as
requested. **Existing exact submitted-URL observations are reused first,
including failures.** Matching normalizes scheme/hostname case, default ports
and an empty root slash, and removes fragments; paths and query strings remain
distinct. Same-domain membership or a shared redirect destination does not
constitute an exact prior submission. Historical and new observations retain
their dates, versions, full per-check results and explicit provenance.

The frozen missing-URL plan links 474 listed targets to existing Cloudflare observations (473 original-project
target links plus one completed page pilot, representing 460 distinct reports), schedules 720 distinct previously unscanned
valid submitted URLs, shares four additional hostname-case/root-slash equivalents,
and retains six invalid entries. For Lighthouse, it links 509 listed targets to existing Lighthouse observations (473 original-project
target links and 36 completed current-session observations, representing 495 distinct source files), schedules 685 distinct missing URLs, shares four equivalents, and retains six invalid entries.
The original retained base attempt wins when several observations match; results
are not selected by success or score. Three earlier duplicate Public Cloudflare
submissions are retained separately and excluded from the primary combined
dataset. The initial all-URL Lighthouse scheduler was stopped; completed unique
observations are reused where no original exact-URL result exists.

Lighthouse is pinned at 13.6.0, with the accessibility and agentic-browsing
categories, a desktop viewport of 1350 × 940 and the original study's desktop
throttling and wait settings. New Chrome is 158.0.8127.37; the original study used
158.0.8127.36. The new User-Agent identifies this study. Each missing URL receives
one navigation in a fresh Chrome profile, with a 150-second wall limit. Every
audit and raw report is retained, including errors, not-applicable and manual
audits. Single-run layout shift is explicitly distinct from the earlier study's
median over repeats. HTML link-name proxies remain separate from Lighthouse
accessibility findings.

Cloudflare uses URL Scanner API v2 with `agentReadiness: true`, the complete
submitted page URL, all returned checks, and the same fixed seven-check Content
Site subset for its descriptive profile. The server's commerce classification
is recorded rather than overridden. The account rejected geographic selection
and bulk scanning; supported individual submissions run at least 10.5 seconds
apart. Result retrieval rotates least-recently-polled reports first and uses at most
two GETs per scheduler iteration, preserving
the one-request-per-second API pacing while preventing polling from delaying
new submissions. This transport adjustment does not change scan options. Public visibility was explicitly approved by the user. The actual scanner
country is retained when reported, otherwise missing; no US location is assumed
from the setting or inferred from a data-center code. Previously accepted scan
IDs are retrieved rather than resubmitted. Pre-connection failures can be retried;
an ambiguous network failure stops for reconciliation. A definitive server-error response is retained as an uncertain submission, never automatically repeated; read-only search can recover its accepted UUID.

API definitions are documented in Cloudflare's [create-scan reference](https://developers.cloudflare.com/api/resources/url_scanner/subresources/scans/methods/create/),
[get-scan reference](https://developers.cloudflare.com/api/resources/url_scanner/subresources/scans/methods/get/)
and [search reference](https://developers.cloudflare.com/api/resources/url_scanner/subresources/scans/methods/list/).
The supported account-specific options and errors are recorded in the frozen
run evidence, rather than inferred from a subscription tier.
The requested custom User-Agent is acknowledged in creation-response metadata;
the provider redacts it in raw request headers. The reported visibility is
retained alongside the requested Public setting.

Tools are serialized within requested hostname and corrected mapped domain:
the technical scan finishes its group before new Lighthouse observations begin,
and those finish before new Cloudflare submissions for that group. The four
concurrent Lighthouse jobs and eight technical jobs therefore use disjoint rate
keys. Domain resources such as robots.txt, sitemaps, DNS and agent manifests remain
origin-level observations even when returned within a page scan. Per-check
request URLs are retained; domain conventions are not counted as independent
page features or used to impute page-level access.
The new origin-latest table groups checks by the scan's final-page origin as a
reporting context. Its request URLs identify the actual checked resources; the
grouping does not independently validate an origin's policy.

No new composite readiness threshold, clinical validation, patient-task
discovery or agent-performance trial is constructed.

## Reproduce

From the workspace root, using Node, Playwright Core 1.62.1, Google Chrome and
Python 3 (standard library). Existing collection directories resume from saved
records; do not switch to a fresh run directory to restart the same scans:

```sh
python3 expanded_audit/prepare_pages.py
node --test expanded_audit/tests/target.test.mjs
node expanded_audit/collect.mjs --frame expanded_audit/config/pages/frame.json --protocol expanded_audit/config/pages/protocol.json --out expanded_audit/runs/pages_full_v2
python3 expanded_audit/summarize_pages.py expanded_audit/runs/pages_full_v2
python3 expanded_audit/verify_pages.py expanded_audit/runs/pages_full_v2
node expanded_audit/build_page_workbook.mjs expanded_audit/runs/pages_full_v2
```

The frozen `config/vendor_delta` plans schedule only missing normalized request
URLs. All 1,204 exact listed strings remain in the exports. To resume the current
Lighthouse and Cloudflare queues (credentials are read from the private ignored
configuration file):

```sh
node expanded_audit/lighthouse_runner/collect.mjs --out expanded_audit/runs/lighthouse_pages_delta_v1 --frame expanded_audit/config/vendor_delta/lighthouse_frame.json
node expanded_audit/cloudflare.mjs --out expanded_audit/runs/cloudflare_pages_delta_v6 --frame expanded_audit/config/vendor_delta/cloudflare_frame.json --batch-size 1 --visibility Public --lighthouse expanded_audit/runs/lighthouse_pages_delta_v1 --reused-lighthouse expanded_audit/config/vendor_delta/lighthouse_no_request_page_ids.json
python3 expanded_audit/summarize_page_vendors.py
python3 expanded_audit/verify_page_vendors.py
```

Do not execute both collection commands in the foreground sequentially if the
intent is concurrent collection; the Cloudflare scheduler itself waits for the
Lighthouse group to finish. Planning is frozen for these runs. The planning
script now indexes completed delta scans and refuses to rewrite plans while an
accepted scan lacks a retrieved result. Its four within-cohort equivalent-URL
links also prevent duplicate new submissions. `revision.json` records this
normalization-only queue adjustment. There is no success-based selection. Across all valid listed strings, 1,180
normalized submitted URLs remain; 18 additional spellings share equivalent
addresses, including 14 already covered by the existing-result links.
`reconcile_cloudflare.mjs --apply` uses GET requests only and runs after collection
to recover server-error submissions when exact URL and start time match uniquely.
Candidate search includes requested and observed redirect hostnames; candidates
still require the full normalized submitted URL and a unique ±120-second start-time
match. Redirect/domain equality alone is never a result match.
Unmatched/ambiguous cases retain their uncertain API outcome without resubmission.

The workbook uses the bundled `@oai/artifact-tool`. Collection code, protocol,
frame, versions and timestamps are frozen in the run directory. Offline
processing scripts and their hashes are stored at summarization. Verification
checks every archive hash, request path/query preservation, cohort joins,
measurement-level separation, unchanged source and homepage-reference files,
and independently recomputed token/link coverage. Pilot runs are engineering
checks rather than a human-validation sample. The extension is exploratory and
was designed after the prior findings were known.

The initial four-target run (`pages_full_v1`) was stopped for a concurrency
adjustment. Its observations are development records and are excluded from
final estimates. Protocol 1.1.1 uses eight globally concurrent targets while
retaining serialized requests within each hostname and mapped domain. The final
run is fresh; no first-run outcomes are carried forward or selected by success.

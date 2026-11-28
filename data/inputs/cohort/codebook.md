# Codebook: Agent-Ready Oncology dataset

> **Exploratory, not pre-registered.** The study's dataset with the 106 hospitals on 91 unreachable websites moved to the addresses the study team confirmed by hand, and the 28 websites new to the study measured in wave `AC-2026-11-25` (block `AC` in websites.csv). Built by `python -m aro.corrected --wave AC-2026-11-25 --export` with the unchanged export code. The study's own dataset is `report/dataset/`; see `report/exploratory/addendum.md`.


Run `T0-2026-11-18` (re-run `T0-2026-11-18r`, edge retry `T0-2026-11-18e`). Built 2026-11-27T16:43:37Z by `src/aro/export.py` from the final analysis. Every value comes from the study's own tables; see `manifest.json` for versions and SHA-256s.

## Permissions before any publication

- **ACS-derived columns** (source `acs` or `frame` below) may be published only within the scope ACS confirms (pre-registration item 17, options A-D in `protocol/acs_permission_request.md`). Credit: "Program list and categories: American College of Surgeons Commission on Cancer, Find a CoC-Accredited Program (accessed 2026). Used with permission."
- **Cloudflare URL Scanner results** (per-website and per-check) wait for Cloudflare's permission before an openly licensed release (README gate 'Cloudflare publication').
- **Cloudflare Radar** data: CC BY-NC 4.0, non-commercial use with attribution.
- Lighthouse results and the study's derivations: this study's own measurements.

## Sources

- **frame**: Study frame (outputs/frame/), built from the ACS CoC list and the NCI site map. *ACS-derived: publication only within the scope ACS confirms (pre-registration item 17).*
- **acs**: ACS Commission on Cancer, Find a CoC-Accredited Program (accessed 2026). *ACS-derived: publication only within the scope ACS confirms (pre-registration item 17).*
- **nci**: NCI-designated cancer centers list and the study's NCI site map (config/nci_sites.csv). *public information (US government).*
- **cms**: CMS: POS Q3 2026, Hospital General Information Oct 2026, FY2027 IPPS impact file, HCRIS 2023-24, Open Payments teaching list; matched by outputs/ccn_match_report.md. *public domain (US government data).*
- **ruca**: USDA ERS RUCA 2020 codes via the Census geocoder. *public domain (US government data).*
- **cloudflare**: Cloudflare URL Scanner API v2 with Agent Readiness (this study's scans). *Cloudflare's results: publishing per-website results waits for Cloudflare's permission (README gate 'Cloudflare publication').*
- **lighthouse**: Google Lighthouse 13.6.0 run by this study (Chrome for Testing 158.0.8127.36, Node 24.22.3). *this study's measurements.*
- **radar**: Cloudflare Radar agent-readiness summary and top-200k ranking. *CC BY-NC 4.0, attribution to Cloudflare Radar.*
- **analysis**: Derived by this study's pre-registered analysis (src/aro/analyze.py). *this study's derivation.*
- **tools**: The tool named in the row's `tool` column: Cloudflare URL Scanner (cloudflare_agent_readiness), the study's RFC 9309 parser applied to the robots.txt Cloudflare recorded (cloudflare_robots), or Lighthouse. *Cloudflare rows: Cloudflare's results, whose publication waits for Cloudflare's permission; robots and Lighthouse rows: this study's measurements.*
- **study**: The study's own run records (run ids, attempts, timestamps). *this study's records.*
- **derived**: Derived by this export from the columns named in the description. *this study's derivation.*

## `websites.csv`

One row per website measured (final origin after redirects). Cloudflare columns are attempt 1 unless prefixed cf2_; Lighthouse columns are the base measurement unless prefixed lh2_ (the 24-h edge retry).

Rows: 780.

| Column | Meaning | Source |
|---|---|---|
| `origin_id` | Stable id of the website (a hash of its origin) | frame |
| `website` | The website's final origin after redirects (scheme://host[:port]); both tools measured this URL | frame |
| `site_id` | Registrable domain (eTLD+1, pinned Public Suffix List via tldextract 5.4.0) | frame |
| `block` | Measurement block: A = NCI site map, measured from 2026-11-18 before ACS approval; B = the rest, after it (item 15) | frame |
| `n_hospitals` | Hospitals and NCI-only programs in the frame whose website this is | frame |
| `final_not_https` | True if the final origin is http rather than https | frame |
| `cf_scan_uuid` | Cloudflare scan id, attempt 1 | cloudflare |
| `cf_report_url` | Cloudflare's page for scan 1 (submitted as public; Cloudflare later unlisted some scans, see cf_final_visibility) | cloudflare |
| `cf_final_visibility` | Visibility Cloudflare reports for scan 1 after it ran: public, or unlisted (Cloudflare unlists failed scans and some others) | cloudflare |
| `cf_submitted_utc` | When the study submitted attempt 1 (UTC) | cloudflare |
| `cf_scan_time_utc` | When Cloudflare ran attempt 1 (UTC); the 24-h rule uses this, else the submission time (item 12) | cloudflare |
| `cf_scanner_colo` | Cloudflare data center that ran attempt 1 (blank when none was recorded) | cloudflare |
| `cf_scanner_country` | Country of that data center | cloudflare |
| `cf_scanner_in_us` | True if attempt 1 ran from a US data center (item 11) | cloudflare |
| `cf_check_set_version` | Hash of the check list Cloudflare returned (pinned: checkset-f7e06c36e478; empty list for scans with no checks) | cloudflare |
| `cf_scan_status` | Study coding of attempt 1: ok (completed, possibly blocked) or scan_failed (Cloudflare could not load the page and no block rule applies; amendment A1) | cloudflare |
| `cf_cloudflare_success` | Cloudflare's own success flag for attempt 1 | cloudflare |
| `cf_scan_error` | Cloudflare's error text for an unsuccessful scan | cloudflare |
| `cf_page_status` | HTTP status Cloudflare's scanner got for the homepage | cloudflare |
| `cf_scanner_blocked` | True if attempt 1 is coded a scanner block (item 1 and amendment A3): scores missing; an H4(b) outcome only if it recurs at least 24 h later | cloudflare |
| `cf_block_kind` | First rule that made attempt 1 a block: page_status (401/403/429/503), homepage_checks_unable (robotsTxt, linkHeaders and markdownNegotiation all unableToCheck), checker_refusal (A3 only); blank if not blocked | derived |
| `cf_checker_refusal` | Amendment A3 coding of the checker's own requests: block, error, partial or blank | cloudflare |
| `cf_checker_robots_status` | HTTP status the checker got for robots.txt (A3) | cloudflare |
| `cf_checker_home_status` | HTTP status the checker got for the homepage (A3) | cloudflare |
| `cf_score_missing` | True if the website is not blocked and has no Content Site score: the scan failed on Cloudflare's side (cf_scan_status scan_failed), a check among the seven was unableToCheck, or the checker was refused without block codes (cf_checker_refusal error). Not set for blocked scans, whose scores are missing because of the block | cloudflare |
| `cf_level` | URL Scanner level (API), 0-5; never compared with isitagentready.com's level (item 13); no hypothesis uses it | cloudflare |
| `cf_level_name` | Name of that level | cloudflare |
| `cf_content_site_score` | Content Site score: round(100 x pass / non-neutral) over robotsTxt, sitemap, linkHeaders, markdownNegotiation, robotsTxtAiRules, contentSignals, dnsAid | cloudflare |
| `cf_content_site_passing_checks` | How many of those 7 checks passed | cloudflare |
| `cf_five_check_score` | The same score without robotsTxtAiRules and contentSignals | cloudflare |
| `cf_h1_robotsTxt` | H1 indicator: robotsTxt passed (blank when the scan is not usable for H1) | cloudflare |
| `cf_h1_sitemap` | H1 indicator: sitemap passed | cloudflare |
| `cf_h1_linkHeaders` | H1 indicator: linkHeaders passed | cloudflare |
| `cf_h1_markdownNegotiation` | H1 indicator: markdownNegotiation passed | cloudflare |
| `cf_h1_robotsTxtAiRules` | H1 sensitivity indicator: robotsTxtAiRules passed | cloudflare |
| `cf_h1_contentSignals` | H1 sensitivity indicator: contentSignals passed | cloudflare |
| `cf_pre_a3_scan_status` | Attempt 1 coded as before amendment A3 (item 24) | cloudflare |
| `cf_pre_a3_scanner_blocked` | Scanner block as before amendment A3 (item 24) | cloudflare |
| `cf_pre_a3_content_site_score` | Content Site score as before amendment A3 (item 24) | cloudflare |
| `cf_pre_a3_five_check_score` | 5-check score as before amendment A3 (item 24) | cloudflare |
| `robots_source` | How robots.txt was read; the study evaluates it with its own RFC 9309 parser (src/aro/robots.py). evidence_body_complete = the whole file is in the response Cloudflare's robotsTxt check recorded (determinate); processor_rules = that response held only a preview cut at 500 characters, or no body, so Cloudflare's own parse of the whole file (meta.processors.robotsTxt) was used (determinate; amendment A4); status_404_allow_all = 404 or 410, an empty file that allows everything (determinate); indeterminate_status_NNN = the response was 401, 403, 429 or 5xx (indeterminate, item 2); evidence_body_truncated_indeterminate = a cut preview and no Cloudflare parse (indeterminate, item 2); unavailable = no usable response and no Cloudflare parse (indeterminate) | cloudflare |
| `robots_http_status` | HTTP status of the final robots.txt response, where the scan recorded one | cloudflare |
| `robots_determinate` | False if robots.txt could not be read: a 401/403/429/5xx response, a cut preview without Cloudflare's parse, or no usable response (item 2, amendment A4) | analysis |
| `robots_refuses_named_ai` | H4(a1): robots.txt disallows the whole site for at least one major AI-search or user-triggered token through a group naming it, or a Cloudflare managed block (config/bots.yaml) | analysis |
| `robots_refuses_star_only` | H4(a2): the same refusal, only through the * group (not AI-specific) | analysis |
| `robots_refuses_training_only` | robots.txt refuses only AI-training tokens (reported separately, not in H4) | analysis |
| `cf2_scan_uuid` | Cloudflare scan id, attempt 2 (only websites blocked or failed at attempt 1; item 4) | cloudflare |
| `cf2_report_url` | Cloudflare's page for scan 2 | cloudflare |
| `cf2_final_visibility` | Visibility Cloudflare reports for scan 2 after it ran: public or unlisted | cloudflare |
| `cf2_scan_time_utc` | When Cloudflare ran attempt 2 (UTC) | cloudflare |
| `cf2_hours_after_first` | Hours from attempt 1 to attempt 2 (scan times, else submission times), rounded to 0.01 h | derived |
| `cf2_scanner_country` | Country of the data center that ran attempt 2 | cloudflare |
| `cf2_scan_status` | Study coding of attempt 2 | cloudflare |
| `cf2_scanner_blocked` | True if attempt 2 is coded a scanner block | cloudflare |
| `cf2_block_kind` | First rule that made attempt 2 a block (as cf_block_kind) | derived |
| `cf2_scan_error` | Cloudflare's error text for an unsuccessful attempt 2 | cloudflare |
| `lh_base_attempt` | Which Lighthouse run is the base measurement: 1, or the 30-min retry after a retryable error (item 5) | lighthouse |
| `lh_outcome` | Base measurement outcome: measured, edge_blocked or error | lighthouse |
| `lh_timestamp_utc` | When the base run finished (UTC) | lighthouse |
| `lh_final_url` | Final URL Lighthouse loaded on the base run | lighthouse |
| `lh_http_status` | HTTP status of the base run's main document | lighthouse |
| `lh_edge_reasons` | Block signals on the base run (e.g. cf-mitigated: challenge, Akamai or Imperva block page) | lighthouse |
| `lh_challenge_passed` | True if the base run was edge-blocked by a challenge that Chrome passed (the page then loaded with HTTP 200) | derived |
| `lh_error_code` | Lighthouse runtime error code of the base run, if any | lighthouse |
| `lh_agentic_fraction` | Agentic pass fraction: audits with score >= 0.9 among applicable agentic-browsing audits (n/a, informative, error, unableToCheck and WebMCP excluded; CLS as the median with its repeats) | analysis |
| `lh_agentic_pass` | Agentic-browsing audits passed | analysis |
| `lh_agentic_n` | Applicable agentic-browsing audits | analysis |
| `lh_agentic_category_score` | Lighthouse's own agentic-browsing category score, 0-1 (descriptive; the study uses the pass fraction). Blank unless the base run measured, as for the other scores (item 5) | lighthouse |
| `lh_accessibility` | Lighthouse accessibility category score (0-1): automated accessibility test results | lighthouse |
| `lh_cls_median` | Cumulative layout shift: median of the base run and its measured CLS repeats (item 5) | analysis |
| `lh_llms_txt_fetch_flag` | Lighthouse's llms.txt fetch problem, if any: soft_404, timeout, fetch_error or http_5xx. Lighthouse scores the audit 0; the study codes it unableToCheck, so it drops out of the pass fraction instead of failing (items 5 and 9) | lighthouse |
| `lh_ard_fetch_flag` | The same for the agent-readiness-document (ARD) audit | lighthouse |
| `lh2_outcome` | Outcome of the 24-h Lighthouse edge retry (run T0-2026-11-18e; only websites edge-blocked on the base run) | lighthouse |
| `lh2_timestamp_utc` | When the edge retry ran (UTC) | lighthouse |
| `lh2_hours_after_first` | Hours from the base run to the edge retry, rounded to 0.01 h | derived |
| `lh2_http_status` | HTTP status of the edge retry's main document | lighthouse |
| `lh2_edge_reasons` | Block signals on the edge retry | lighthouse |
| `edge_block_confirmed` | H4(b): blocked on the first run and again at least 24 h later, by Cloudflare attempt 2 or the Lighthouse edge retry | analysis |
| `edge_block_tool` | Which tool confirmed it: cloudflare, lighthouse or cloudflare+lighthouse | analysis |
| `edge_block_gap_h` | Hours between the two observations that confirmed it, rounded to 0.1 h; when both tools confirmed it, Cloudflare's gap | analysis |
| `edge_block_us_vantage` | Confirmed block seen at least once from the US (item 11 sensitivity) | analysis |
| `edge_block_cf_source` | For a Cloudflare confirmation: cloudflare_page (page status or homepage checks) or cloudflare_checker (exists only under A3; item 24) | analysis |
| `in_radar_top200k` | True if the website's registrable domain is on Cloudflare Radar's top-200k ranking list (dataset ranking_top_200000, 'Unordered top 200000 from 2026-11-09 to 2026-11-16'; see manifest.json), the same match as H1's popularity check | radar |

## `hospitals.csv`

One row per hospital (ACS CoC list) or NCI-only program in the frame. A hospital inherits its website's results (join on origin_id).

Rows: 1,374.

| Column | Meaning | Source |
|---|---|---|
| `hospital_id` | Stable id of the frame row | frame |
| `source` | coc = a row of the ACS CoC list; nci_only = an NCI-only program with no CoC row | frame |
| `name` | Hospital or program name as listed | acs |
| `city` | City as listed | acs |
| `state` | State as listed | acs |
| `coc_category` | CoC program category, full name as listed by ACS (e.g. Academic Comprehensive Cancer Program, Integrated Network Cancer Program); a program with several categories lists them joined by '; '; config/tiers.yaml maps the names to tiers; blank = missing | acs |
| `nci_center_id` | NCI center this row represents (its primary adult hospital, or one campus hospital of a multi-campus center), if any | nci |
| `nci_designation` | NCI designation of that center | nci |
| `tier` | Study tier: nci; academic (an ACAD or NCI-designated CoC category not matched to a center, or an IPPS resident-to-bed ratio of 0.25 or more); large_community; small_community; missing (excluded and counted); descriptive (VA, pediatric, Puerto Rico) | analysis |
| `tier_score` | Tier score used by H2's trend: NCI 4, academic 3, large community 2, small community 1 | analysis |
| `descriptive_only` | True for VA, pediatric and Puerto Rico rows (described, not compared) | frame |
| `excluded_reason` | Why a row has no website to measure, if so | frame |
| `listed_url` | Website as listed | acs |
| `fix_rule` | Documented listed-URL fix applied, if any (config/url_fixes.csv, config/nci_sites.csv) | frame |
| `resolution_status` | Result of redirect resolution for the listed URL (an unreachable one is kept as listed; item 8) | frame |
| `origin_id` | The website measured for this row (join to websites.csv); blank = no usable website | frame |
| `website` | That website's final origin | frame |
| `cluster_id` | Cluster of rows sharing websites or registrable domains (the unit of the cluster-robust statistics) | frame |
| `ccn` | CMS Certification Number matched to the row (automated; blank = unmatched) | cms |
| `rural` | True if the hospital's census tract (Census geocoder) has RUCA 2020 code 4-10; blank = no code | ruca |
| `safety_net` | True if DSH% is in the top quartile within the state among IPPS hospitals; blank outside IPPS | cms |
| `beds` | Beds (CMS) | cms |
| `ownership` | Ownership (CMS) | cms |
| `measured` | True if the website's attempt-1 Cloudflare scan completed or was blocked (item 6) | analysis |
| `in_h4_population` | True if measured and in a modeled tier (items 6 and 22) | analysis |

## `reliability_pairs.csv`

The 100 websites of the H3 reliability re-run (item 20), with each tool's first and re-run values.

Rows: 100.

| Column | Meaning | Source |
|---|---|---|
| `origin_id` | Website (join to websites.csv) | frame |
| `sample_tier` | Tier used for the within-tier draw (item 20) | analysis |
| `cf_first_score` | Content Site score, first measurement | cloudflare |
| `cf_rerun_score` | Content Site score, re-run (run T0-2026-11-18r) | cloudflare |
| `cf_rerun_scan_status` | Study coding of the re-run scan (ok or scan_failed) | cloudflare |
| `cf_rerun_scanner_blocked` | True if the re-run scan is coded a scanner block (then it has no score) | cloudflare |
| `cf_rerun_score_missing` | True if the re-run scan is not blocked but has no Content Site score (as cf_score_missing) | cloudflare |
| `cf_rerun_hours_after_first` | Hours from the first Cloudflare scan to the re-run scan (scan times, else submission times), rounded to 0.01 h | derived |
| `lh_first_fraction` | Lighthouse agentic pass fraction, first base measurement | analysis |
| `lh_rerun_fraction` | Lighthouse agentic pass fraction, re-run base measurement | analysis |
| `lh_rerun_outcome` | Outcome of the re-run's base measurement | lighthouse |
| `lh_rerun_hours_after_first` | Hours from the first Lighthouse base run to the re-run's, rounded to 0.01 h | derived |

## `radar_benchmark.csv`

Cloudflare Radar agent-readiness pass rates by check for the Mondays pulled: the global top-200k ('top200k_all'), used by H1, and 'Health & Fitness' (context only; rates per amendment A2). CC BY-NC 4.0.

Rows: 92.

| Column | Meaning | Source |
|---|---|---|
| `date` | Monday of the Radar release (the study pulled 2026-11-09 and 2026-11-16; H1 uses 2026-11-16) | radar |
| `category` | top200k_all = the global top-200k domains (H1's benchmark); Health & Fitness = Radar's consumer-health category (context only) | radar |
| `check_id` | Cloudflare Agent Readiness check | radar |
| `pass_rate` | Share of successfully scanned domains that pass the check (0-1) | radar |
| `meta_date` | Release date Radar reports (meta.date) | radar |
| `last_updated` | When Radar last updated the release (meta.lastUpdated) | radar |
| `successful_domains` | Domains Radar scanned successfully, as reported (the global count, even for a category) | radar |
| `total_domains` | Domains Radar tried to scan, as reported | radar |
| `rate_denominator` | Count the pass rate is divided by: successful_domains for top200k_all, the category's own count for Health & Fitness (amendment A2) | radar |
| `normalization` | Radar's normalization setting for the request (RAW_VALUES) | radar |
| `raw_path` | The stored Radar response, relative to the project folder | radar |

## `checks_long.parquet / checks_long.csv.gz`

One row per website x tool x check or audit x run and attempt: all 23 Cloudflare checks (excluded ones coded not_run), the parsed robots.txt rule for every token in config/bots.yaml, and all 83 pinned Lighthouse audits, with status, score, evidence, time and the scan or report reference. Runs: T0-2026-11-18 (blocks A and B; Cloudflare attempts 1 and 2), T0-2026-11-18r (H3 re-run) and T0-2026-11-18e (24-h Lighthouse edge retry). Sources: Cloudflare (licence as above) and Lighthouse.

Rows: 159,979.

| Column | Meaning | Source |
|---|---|---|
| `run_id` | T0-2026-11-18 (main run), T0-2026-11-18r (H3 re-run) or T0-2026-11-18e (24-h Lighthouse edge retry) | study |
| `origin_id` | Website (join to websites.csv) | frame |
| `origin` | The website's final origin | frame |
| `final_url` | Final URL the tool reached, where recorded | tools |
| `tool` | cloudflare_agent_readiness (the 23 checks), cloudflare_robots (the study's robots.txt verdict per token) or lighthouse (the 83 pinned audits) | study |
| `tool_version` | Cloudflare check set (checkset-e3b0c44298fc = a scan with no checks), rfc9309-aro (the study's robots.txt parser) or the Lighthouse version | tools |
| `check_id` | Check, robots token (robots:<token>) or audit id | tools |
| `check_title` | Title of the check or audit, where the tool gives one | tools |
| `group` | Cloudflare check group, robots, or Lighthouse category (agentic-browsing or accessibility) | tools |
| `status` | Cloudflare: pass, fail, neutral, unableToCheck, not_run (excluded or no checks); robots: allowed, refused, indeterminate; Lighthouse: pass, fail, n/a, informative, error, unableToCheck (a failed helper fetch), edge_blocked | tools |
| `score` | Lighthouse rows: Lighthouse's audit score (0-1); blank where the study codes the audit n/a, informative, error, unableToCheck or edge_blocked. Cloudflare rows: the study's 0/1 coding of pass (1) and fail (0); blank otherwise. Robots rows: blank | tools |
| `numeric_value` | Numeric value the tool reported (e.g. CLS), where any | tools |
| `evidence` | What the tool saw: request URL, response status, key headers, message code and details or snippet (JSON) | tools |
| `timestamp_utc` | When the row was recorded (UTC; Cloudflare rows: when the tables were last re-derived from the stored raw JSON) | study |
| `scan_uuid` | Cloudflare scan id (Cloudflare and robots rows); blank on Lighthouse rows | tools |
| `report_path` | Stored raw result, relative to the project folder (data/raw/...); the raw files are not part of the dataset | study |
| `attempt` | Cloudflare attempt (1, or 2 for the 24-h retry) or Lighthouse run number (1 = first run; retries and CLS repeats follow) | study |
| `site_id` | Registrable domain of the website | frame |

Booleans are written True/False; a blank cell means not applicable or not measured.

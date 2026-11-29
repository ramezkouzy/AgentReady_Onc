# External comparator panels

The extension contains 52 fixed URLs: 12 oncology-reference portals, 20 banking/consumer-finance portals and 20 consumer/travel/retail portals. The frame and analysis rules were frozen at 2026-11-29 01:32:30 UTC (November 28 locally), before study-client collection. No unsuccessful site was replaced. These are purpose-selected panels, not a probability sample, verified traffic ranking or regulatory match.

## Findings

| Panel | Interpretable raw HTML | Interpretable browser HTML | Raw restriction proxy | Browser restriction proxy |
|---|---:|---:|---:|---:|
| Oncology reference | 10/12 | 12/12 | 2/12 | 0/12 |
| Banking/consumer finance | 19/20 | 19/20 | 1/20 | 0/20 |
| Consumer/travel/retail | 13/20 | 17/20 | 5/20 | 3/20 |

Restriction means HTTP 401/403/429 or the frozen challenge signature. Interpretable HTML does not establish WAF absence. It establishes successful retrieval by this client in this visit. The banking results contradict universal blocking within this selected panel, without establishing a causal regulatory effect or generalizing to all banks, pages or agents.

Across comparators, Markdown negotiation and useful Link headers each had zero positives among 33 determinate cases, with 19 unknown each. llms.txt met the frozen approximate-token size rule in 6/50 determinate cases, with two unknown. The protocol panel had one positive among 33 determinate cases, with 19 unknown. That observation was Airbnb OAuth discovery including an `ai_agent` scope. [Parsed public metadata](../data/comparators/2026-11-28/positive_protocol_evidence.json) and its source hash are preserved. Authenticated functionality was not tested. Markdown `/index.md` fallback remains unmeasured; the finite protocol panel does not establish universal absence of APIs/MCP elsewhere.

## Exact client identity

The unchanged `collect.mjs`, `extract.mjs` and `target.mjs` have the original combined fingerprint `0eed38cf1246ab077bdcbc42b3f4c2c2a7db6d398a46e32a8563f7956e72ab14`. Chrome 158.0.8127.37, Node v24.22.3, protocol 1.1.1 and the identifying User-Agent match exactly. Both isolated raw HTTP and a fresh JavaScript-enabled browser were used.

The unchanged `targeted_composite.mjs` uses the original supplement's Node v22.14.0, User-Agent, validators, resource protocol, finite paths, timeouts and rate limits. Core HTTP/navigation timeouts remain 18/22 seconds; targeted resource HTTP timeout remains 20 seconds. Both phases retain their original eight-job global concurrency, host/domain serialization, two-second gaps, body limits, TLS verification and passive browsing policies. No login, forms, purchases, appointment tasks or deliberate challenge bypass occurred. No Lighthouse or Cloudflare scanner API was invoked.

The completed collection contains 52 core records, 794 initial endpoint records and 31 declared same-origin sitemap follow-ups. Resource jobs were frozen after core final-document observations. Declared sitemap follow-ups were frozen after the complete initial endpoint pass. An earlier unexecuted discovery draft was superseded before any discovery request; the final job list was identical. Every valid final planned job has a record. There were no retries or outcome-based substitutions. Denial, transport failure, incompatible documents and other inconclusive observations remain unknown when they cannot establish a feature value.

See the [collection manifests](../data/comparators/2026-11-28/collection_manifests/) and [frozen analysis plan](../data/comparators/2026-11-28/analysis_plan.json).

## Selection, denominators and scoring

The reference group covers federal research/information, professional organizations and advocacy/support. ClinicalTrials.gov is not exclusively cancer-specific. Three portals share NIH affiliation; domains are not independent institutions. The consumer group includes ten retail portals, nine travel portals and Uber. The finance group contains 19 bank portals and American Express consumer-finance services. Exact URLs, affiliation labels and subtypes remain in the frame.

Primary results are client access outcomes and individual discovery signals. Restriction prevalence uses returned-status denominators with transport unknowns explicitly retained. Interpretable-HTML and transport-outcome rates use all valid requested addresses. Resource rates use determinate denominators and show unknowns, alongside all-target lower/upper bounds. Wilson intervals are descriptive conditional on the selected addresses and assume independence; shared affiliation/infrastructure limits that approximation. No population-level ranking or p-value screening is presented.

The unchanged 15-component composite is secondary. A separately frozen sector-neutral sensitivity excludes the eight-point healthcare JSON-LD term and scales the remaining 92 points to 100, requiring all remaining 14 variables. It alters no original oncology score. Complete composites exist for 8/12 reference, 10/20 finance and 5/20 consumer portals. Their medians describe selected complete cases, not whole sectors.

Robots results are declared exact-path policies for OAI-SearchBot, Claude-User and PerplexityBot, not tested behavior of those bots. llms.txt uses the frozen approximate bytes/4 rule and 32,768 ceiling. Protocol positives require minimum discovery structure or observed WebMCP, not full conformance or functional authentication. External sitemap declarations remain unresolved absent a same-origin positive. All measurement rules remain separately documented from collection completion.

## Oncology comparison and limits

The core comparison reuses original oncology `collect.mjs` observations, without substituting later targeted outcomes. It includes 1,180 valid normalized requested addresses after deterministic first-sorted-page-ID deduplication, without success filtering. The original 1,204-string frame, 1,374 program records and 636 complete-string scores are unchanged. The comparison has 623 complete oncology scores after address deduplication; this denominator/selection change is not a loss of original scores.

The frozen oncology core observed raw restriction proxies in 103/972 returned responses and browser restriction proxies in 11/992 returned responses, with 208/188 unresolved transports respectively. Interpretable raw/browser HTML acquisition covered 814/1,180 and 912/1,180 addresses. Root-request and path/query strata are separate. Returned-response percentages must not conceal transport uncertainty.

The contextual oncology resource/composite rows retain mixed-provider, mixed-date evidence. A separate direct-only sensitivity applies the same validators to direct follow-up endpoints without importing provider negatives. That subset was selected for prior missingness and lacks many full endpoint panels; neither comparison is an identical-wave, representative resource experiment.

Curated active brand portals and archival registry-listed oncology addresses differ in potential URL staleness, path depth, geography, scale and technical/institutional dependence. Regulation, sector and anti-agent policy cannot be isolated as causes. Banking and healthcare regulatory frameworks are not equivalent. The consumer panel was a proposed upper benchmark, not an assumed higher-scoring group. Discovery signals do not establish clinical accuracy, accessibility conformance or task completion.

## Evidence and reproduction

The package contains measured inputs, all 780 comparator cell decisions, endpoint decisions, core outcomes, direct-only sensitivities, fixed jobs, protocols, redacted transport records, parsed public discovery metadata and hashes. Raw HTML/DOM/session archives remain local. Original-record hashes refer to unredacted bytes; the repository manifest hashes exported bytes.

`python scripts/reproduce_comparators.py` regenerates four substantive tables, figures and HTML from measured inputs without network requests. Independent checks verify weighted scoring, bounds, neutral scoring and summary denominators. The local archive check verified exact runtime identity, every planned unique job, body hashes and unchanged oncology score inputs, hashing 1,977 evidence/code files. Portable checks do not claim to re-verify absent raw files.

This is an extension designed after the original study. Its panel rules were fixed before its own collection, but no preregistration claim is made. The [standalone report](../results/comparators-2026-11-28/comparator_report.html) keeps these distinctions visible.

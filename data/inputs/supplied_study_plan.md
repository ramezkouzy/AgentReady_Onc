# National Audit of AI Agent Readiness Across ACS Commission on Cancer–Accredited Programs

## 1. Study Objective & Rationale

**Working Title:** *Are U.S. Cancer Center Websites Ready for AI Agents? A Cross-Sectional Infrastructure Audit of ACS Commission on Cancer–Accredited Programs*

Patients, caregivers, and referring clinicians increasingly rely on AI assistants to navigate cancer care—locating accredited centers, verifying available services, and finding intake information. Controlled experiments show that agent-ready web architecture nearly doubles browser-agent task success (89.3% vs. 49.3%; [Elnaffar & Rashidi, arXiv:2607.12056](https://arxiv.org/abs/2607.12056)), yet internet-wide scans indicate that fewer than 4% of top domains support machine-native content delivery ([Cloudflare Radar, April 2026](https://blog.cloudflare.com/agent-readiness)).

This study conducts a fully automated, reproducible cross-sectional audit of all **~1,200–1,400 American College of Surgeons (ACS) Commission on Cancer (CoC)–accredited programs**—which collectively treat approximately 70%–75% of U.S. cancer patients ([ACS CoC](https://www.facs.org/quality-programs/cancer-programs/commission-on-cancer/))—to measure baseline AI agent readiness, identify institutional and geographic disparities, and benchmark oncology web infrastructure against peer industries. Because all inputs are publicly accessible web assets with no protected health information (PHI) and no form submissions, the study is IRB-exempt and executable within a single weekend.

---

## 2. Study Cohort & External Benchmarks

### Primary Cohort
* **All ACS CoC–Accredited Cancer Programs (~1,200–1,400 facilities):** Extracted from the official ACS CoC directory, spanning NCI-Designated Comprehensive/Network, Academic Comprehensive, Comprehensive Community, Community, Integrated Network, Veterans Affairs, Pediatric, and CoC Rural programs ([ACS CoC Accreditation](https://www.facs.org/quality-programs/cancer-programs/commission-on-cancer/coc-accreditation/); [PMC13186605](https://pmc.ncbi.nlm.nih.gov/articles/PMC13186605/)).
* **Universal Audit Targets (100% Applicability):** To avoid missingness across community and rural hospitals, every program is audited at two universally present surfaces:
  1. **Root Domain (`/`):** Site-wide bot policies, discovery files, Markdown negotiation, and `.well-known` protocol manifests.
  2. **Cancer Program Landing Page (`program_url`):** The canonical public cancer-care landing page listed for each accredited program, audited for server-side rendering, structured healthcare markup, semantic HTML/ARIA controls, freshness signals, and automated WCAG accessibility.

### Cross-Sector Benchmark Cohorts (Run Through the Identical Pipeline)
1. **Regulated Compliance Peers (n = 20 major U.S. banks/insurers):** Controls for enterprise WAF/security posture in another heavily regulated sector.
2. **High-Traffic Consumer Platforms (n = 20 major airlines and retail sites):** Benchmarks dynamic consumer web stacks against hospital web stacks.
3. **National Oncology Anchors (n = 10 federal and patient-advocacy portals, e.g., `cancer.gov`, `nccn.org`, ACS, PanCAN):** Compares national oncology reference hubs against local treatment centers.
4. **Macro Internet Baseline:** Published adoption rates across the top 200,000 domains from [Cloudflare Radar](https://blog.cloudflare.com/agent-readiness) and the 1,183-site corpus from [agent-ready.dev](https://agent-ready.dev/what-is-an-agent-ready-website).

---

## 3. Pre-Specified Endpoints

### Primary Endpoint
* **Composite Agent-Readiness Index (0–100 continuous score):** The sum of four equally weighted 25-point domain sub-scores (*Access & Bot Governance*, *Machine-Readable Delivery*, *Semantic & JS Interpretability*, and *Protocols & Trust Signals*), operationalized from [Cloudflare's Agent Readiness framework](https://blog.cloudflare.com/agent-readiness) and [Elnaffar & Rashidi (2026)](https://arxiv.org/abs/2607.12056).

### Secondary Endpoints
1. **Functional Agent Accessibility (binary pass/fail):** Proportion of programs that simultaneously return HTTP 200 without a WAF/CAPTCHA block, permit user-triggered AI retrieval agents in `robots.txt`, and expose ≥50% of rendered landing-page text in raw server-side HTML.
2. **Accidental vs. Intentional AI-Blocking Rate:** Proportion of programs blocking user-triggered retrieval agents (`OAI-SearchBot`, `Claude-User`, `PerplexityBot`) either via blanket CDN/WAF rules or indiscriminate `robots.txt` directives, versus programs distinguishing training crawlers (`GPTBot`, `ClaudeBot`, `CCBot`) from live retrieval.
3. **Domain-Level vs. Landing-Page Divergence:** Proportion of subpath-hosted cancer programs whose root health-system domain blocks or omits machine-readable discovery files regardless of landing-page quality.
4. **Cross-Sector Readiness Gap:** Difference in median Composite Agent-Readiness Index between CoC cancer programs and each external benchmark cohort.
5. **Accessibility–Agent Readiness Alignment:** Rank correlation between automated WCAG accessibility (`axe-core`) and the Composite Agent-Readiness Index.

---

## 4. Variable Dictionary

### A. Dependent Website Variables (Scored into the 0–100 Index)

| Domain (25 pts each) | Variable Name | Type | Operational Definition & Scoring |
| :--- | :--- | :--- | :--- |
| **1. Access & Bot Governance** | `http_status_raw` / `waf_block_flag` | Categorical / Binary | Raw HTTP `GET` returns 200 OK with no 403/429/CAPTCHA challenge (10 pts). |
| | `robots_txt_present` | Binary | Valid `robots.txt` reachable at `root_domain` (5 pts). |
| | `user_agent_policy_class` | Categorical | Permits user-triggered retrieval bots (`OAI-SearchBot`, `Claude-User`, `PerplexityBot`); classified as `allow_all`, `train_block_only`, `blanket_ai_block`, or `disallow_all` (5 pts if user-triggered agents allowed). |
| | `content_signal_present` | Binary | Explicit `Content-Signal` directive (`ai-train`, `ai-input`, `search`) in `robots.txt` (5 pts). |
| **2. Machine-Readable Delivery** | `sitemap_xml_present` | Binary | Valid XML sitemap linked in `robots.txt` or reachable at `/sitemap.xml` (5 pts). |
| | `link_header_rfc8288` | Binary | HTTP `Link` response header (RFC 8288) advertising machine-readable resources (5 pts). |
| | `markdown_negotiation_ok` | Binary | Returns `text/markdown` on `Accept: text/markdown` or supports `/index.md` fallback (10 pts). |
| | `llms_txt_present` / `llms_txt_tokens` | Binary / Continuous | Reachable `/llms.txt` under a single-context-window token ceiling (5 pts). |
| **3. Semantic & JS Interpretability** | `ssr_text_ratio` | Continuous (0.0–1.0) | Ratio of clean visible text length in raw HTTP HTML vs. headless Playwright-rendered DOM on `program_url` (10 pts scaled). |
| | `json_ld_healthcare_schema` | Binary + List | Valid Schema.org JSON-LD using healthcare or organizational types (`Hospital`, `MedicalOrganization`, `Physician`, `FAQPage`) (8 pts). |
| | `semantic_landmarks_aria` | Continuous / Binary | Presence of `<main>`, `<nav>`, single `<h1>`, and properly labeled `<input>`/`<button>` controls (`aria-label` or `<label>`) on `program_url` (7 pts). |
| **4. Protocols & Trust Signals** | `canonical_url_present` | Binary | Valid `<link rel="canonical">` tag on `program_url` (5 pts). |
| | `temporal_freshness_signal` | Binary | Present HTTP `Last-Modified`, JSON-LD `dateModified`, or parseable visible update timestamp (5 pts). |
| | `agent_protocol_manifest` | Binary + List | Presence of any declared capability manifest: `/.well-known/mcp/server-card.json`, `/.well-known/api-catalog` (RFC 9727), OAuth discovery (RFC 8414/9728), or WebMCP `toolname` attributes (10 pts). |
| | `html_to_text_efficiency` | Continuous | Clean text bytes divided by raw HTML bytes (proxy for token bloat; 5 pts scaled). |

### B. Non-Scored Technical Covariates
* `cms_platform`: Auto-fingerprinted CMS/framework (e.g., Adobe Experience Manager, Sitecore, Drupal, WordPress, Next.js/React, custom).
* `waf_cdn_vendor`: Detected edge/WAF layer from response headers (Cloudflare, Akamai, Imperva, AWS CloudFront, Fastly, none detected).
* `wcag_axe_score`: Automated accessibility pass rate and critical/serious violation counts via `axe-core` during the Playwright pass.
* `page_html_kb` & `estimated_tokens`: Raw HTML payload size and estimated token count of `program_url`.

### C. Independent Institutional & Health-Equity Predictors
* **CoC Accreditation Category:** NCI-Designated Comprehensive/Network, Academic Comprehensive, Comprehensive Community, Community, Integrated Network, Veterans Affairs, Pediatric, or CoC Rural ([ACS CoC](https://www.facs.org/quality-programs/cancer-programs/commission-on-cancer/coc-accreditation/)).
* **Domain & Governance Topology:** Dedicated root domain (e.g., `mdanderson.org`), institutional subdomain (`cancer.ucsf.edu`), or nested health-system subpath (`system.org/locations/hospital-cancer`), plus `health_system_cluster_id` derived from shared `root_domain`.
* **Geographic & Social Equity Strata:** U.S. Census region; Rural-Urban Continuum Code (RUCC 1–3 metropolitan vs. RUCC 4–9 rural, matching the [ACS CoC Rural Accreditation threshold](https://www.facs.org/for-medical-professionals/news-publications/news-and-articles/bulletin/2026/october-november-2026-volume-111-issue-9/new-coc-accreditation-category-addresses-gaps-in-rural-cancer-care/)); and county/ZIP-level **CDC Social Vulnerability Index (SVI)** quartiles (mirroring [PMC13186605](https://pmc.ncbi.nlm.nih.gov/articles/PMC13186605/)).

---

## 5. Program Classification Archetypes

For intuitive clinical and policy reporting, every audited cancer program is assigned to one mutually exclusive archetype:

1. **WAF-Walled:** Public landing page returns HTTP 403/429/CAPTCHA or `robots.txt` blanket-blocks user-triggered AI agents.
2. **JS-Opaque:** Accessible via HTTP 200, but `ssr_text_ratio < 0.50` or lacks both semantic landmarks and Schema.org JSON-LD.
3. **SEO-Solid, Agent-Passive:** Clean SSR HTML (`ssr_text_ratio >= 0.50`), sitemap, and Schema.org markup, but no Markdown delivery, `llms.txt`, `Content-Signal`, or `.well-known` capability manifests.
4. **Agent-Ready:** Passes Functional Agent Accessibility *and* implements at least one machine-native delivery or protocol layer (`Accept: text/markdown`, scoped `llms.txt`, `Content-Signal`, or `.well-known` manifests).

---

## 6. Step-by-Step Execution Plan (48 Hours)

### Step 1 — Cohort Assembly & Domain Deduplication (Friday Evening, 2–3 Hours)
1. Compile the full table of ~1,200–1,400 ACS CoC–accredited programs (`program_id`, `program_name`, `coc_category`, `city`, `state`, `zip`, `program_url`) alongside the 50 external benchmark URLs.
2. Normalize URLs and extract `root_domain` and `domain_topology` (`root`, `subdomain`, `subpath`).
3. **Deduplicate root-level targets:** Because multi-hospital systems (e.g., HCA, Ascension, CommonSpirit) share one `root_domain` across dozens of CoC sites, fetch root-level files (`/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/.well-known/*`) once per unique `root_domain` while executing landing-page audits per `program_url`.

### Step 2 — Pass 1: Asynchronous Raw HTTP Audit (Saturday Morning, 2–3 Hours)
1. Run an asynchronous Python `httpx` crawler (`concurrency=15`, 20-second timeout, 1 retry, transparent research `User-Agent`, zero stealth/CAPTCHA bypasses) across all unique root domains and program landing pages.
2. Extract and store raw JSONL logs for all HTTP status codes, headers (`Link`, `Last-Modified`, WAF/CDN signatures), `robots.txt` parsed per bot family, `sitemap.xml`, `llms.txt`, `Accept: text/markdown` responses, `.well-known` manifests, raw HTML text, and Schema.org JSON-LD blocks.

### Step 3 — Pass 2: Headless Playwright & Accessibility Audit (Saturday Afternoon, 4–5 Hours)
1. Run headless Playwright Chromium (`concurrency=6–8`, 30-second timeout, network-idle wait) across all non-WAF-blocked `program_url` targets and external benchmarks.
2. Extract rendered DOM visible text (to compute `ssr_text_ratio`), semantic landmarks, ARIA/input label coverage, and inject `axe-core` to record automated WCAG accessibility metrics.
3. Capture deterministic timestamps for the entire crawl window (e.g., single 24-hour snapshot) to ensure temporal comparability.

### Step 4 — External Linkage & Manual Validation Audit (Sunday Morning, 3 Hours)
1. Merge the crawl dataset by ZIP/county FIPS with USDA RUCC rurality codes and CDC SVI quartiles.
2. **Parser Validation Sample:** Manually audit a stratified random sample of **30 CoC programs** (5 per major CoC category) against live browser inspection to verify WAF-block detection, `robots.txt` classification, and JSON-LD extraction; report inter-method agreement (Cohen's $\kappa$) in the Methods section.

### Step 5 — Statistical Analysis & Figures (Sunday Afternoon, 4 Hours)
1. **Descriptive Statistics:** Report medians (IQRs) for the Primary Endpoint and percentages for all secondary endpoints and archetypes across CoC categories and benchmark industries. Compare unadjusted group differences using Kruskal-Wallis and Pearson $\chi^2$ tests.
2. **Clustered Multivariable Modeling (Handling Shared Health Systems):** Because multiple CoC hospitals share one health-system web stack, fit:
   * A **linear mixed-effects model** (random intercept for `root_domain`) predicting the 0–100 Composite Agent-Readiness Index.
   * A **clustered logistic regression** (cluster-robust standard errors by `root_domain`) predicting binary Functional Agent Accessibility.
   * Fixed-effect predictors in both models: CoC accreditation category, rurality (RUCC 4–9 vs. 1–3), CDC SVI quartile, domain topology (dedicated root vs. subdomain vs. subpath), and WAF/CDN vendor.
3. **Mechanistic & Sensitivity Analyses:**
   * Spearman rank correlation between `wcag_axe_score` and the Composite Agent-Readiness Index.
   * Sensitivity analysis re-running models at the **unique `root_domain` level** (1 observation per health system) to confirm that large multi-hospital chains do not distort national estimates.
   * Sensitivity check using alternative domain weightings (e.g., excluding emerging `.well-known` manifests) to verify ranking stability.

---

## 7. Anticipated Findings & Core Limitations

### Anticipated Findings
* **Wide gap between SEO hygiene and true agent readiness:** Most CoC programs will cluster in the *SEO-Solid, Agent-Passive* or *WAF-Walled* archetypes, with single-digit adoption of Markdown negotiation, `llms.txt`, `Content-Signal`, and `.well-known` manifests—mirroring [Cloudflare Radar's](https://blog.cloudflare.com/agent-readiness) broader internet baseline.
* **Enterprise WAFs and subpath governance as structural bottlenecks:** Multi-hospital systems and academic medical centers running strict enterprise WAFs will exhibit high rates of accidental blocking of user-triggered AI assistants, while subpath-hosted community programs will score lower on root-level discoverability than freestanding centers.
* **Actionable digital-equity gradient:** Rural (RUCC 4–9) and high-SVI community cancer programs are likely to lag NCI/academic centers on structured Schema.org markup and server-side rendering, pointing to concrete, low-cost fixes (clean SSR HTML, explicit user-agent `robots.txt` rules, and healthcare JSON-LD) that any hospital web team can deploy immediately.

### Key Limitations to Pre-Specify
* **Static infrastructure proxy:** This audit measures machine-readability and access infrastructure rather than live end-to-end LLM reasoning accuracy (which can still fail even on well-structured sites; [Elnaffar & Rashidi, 2026](https://arxiv.org/abs/2607.12056)).
* **Point-in-time snapshot:** Web standards (`llms.txt`, `Content-Signal`, MCP Server Cards, WebMCP) are evolving rapidly; results represent a dated baseline suited for a 12-month longitudinal follow-up.
* **WAF sensitivity to crawl origin:** Automated cloud IPs can trigger stricter WAF challenges than residential browsers; recording raw HTTP headers and validating a 30-site subsample manually mitigates misclassification.

---

## 8. Key References
1. Elnaffar, S. & Rashidi, F. (2026). *Designing Agent-Ready Websites for AI Web Agents: A Framework for Machine Readability, Actionability, and Decision Reliability*. [arXiv:2607.12056](https://arxiv.org/abs/2607.12056).
2. Jesus, A. & Morrison, V. (April 2026). *Introducing the Agent Readiness score. Is your site agent-ready?* [Cloudflare Blog](https://blog.cloudflare.com/agent-readiness).
3. Agent Ready (August 2026). *What is an agent-ready website? Definition and evidence*. [agent-ready.dev](https://agent-ready.dev/what-is-an-agent-ready-website).
4. American College of Surgeons. *Commission on Cancer (CoC) Accreditation & Standards*. [facs.org](https://www.facs.org/quality-programs/cancer-programs/commission-on-cancer/coc-accreditation/).
5. American College of Surgeons Bulletin (November 2026). *New CoC Accreditation Category Addresses Gaps in Rural Cancer Care*. [facs.org](https://www.facs.org/for-medical-professionals/news-publications/news-and-articles/bulletin/2026/october-november-2026-volume-111-issue-9/new-coc-accreditation-category-addresses-gaps-in-rural-cancer-care/).
6. Geospatial Analysis of Commission on Cancer–Accredited Centers and Social/Environmental Vulnerability (December 2025). [PMC13186605](https://pmc.ncbi.nlm.nih.gov/articles/PMC13186605/).

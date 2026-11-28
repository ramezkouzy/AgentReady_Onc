# Addendum: corrected addresses, "could anything get in?", other criteria and US regions

**Exploratory, not pre-registered. Private draft, 2026-11-26; H4 finalized on 2026-11-27 after the wave's 24-hour re-check.** The owner asked for these analyses on 2026-11-25, after the final results had been seen. They do not change the study's four pre-registered results (`report/report.md`). The tables behind every number are in `report/exploratory/exploratory_tables.xlsx`.

## In plain words
- **The hunch:** the websites the tools couldn't read might simply be the least agent-ready.
- **What we found: mostly not.** Most of those failures were dead or outdated addresses on the ACS list.
  - The owner's team looked up the current website of the 106 hospitals on the 91 unreadable websites.
  - Once those hospitals point to their real websites, the tools read almost all of them. All 28 newly scanned websites loaded in Lighthouse, and Cloudflare read 24 of them.
- **"Could anything get in?" (hospitals in the four compared tiers):**
  - Both tools could read the homepage for 80.5% of hospitals with the corrected addresses, against 73.3% with the listed ones.
  - Neither tool could read it for 2.6% of hospitals (34), against 10.7% (138).
- **Turning AI away (H4) goes down, not up, with the right addresses:** 16.7% of hospitals (95% CI 12.2–21.8%), against 19.6%. Many "blocks" were dead addresses that didn't answer; their hospitals' real websites mostly let the scans in.
  - The figure is final for the wave. The 4 newly blocked websites were scanned again about 25 hours later, and all 4 blocked the scanner again. That added 4 hospitals and moved H4 from the provisional 16.4% to 16.7%.
  - Under the original coding of checker refusals it is 11.9% (95% CI 8.1–16.5%). The lower bound is under 10%, so that version would not meet the pre-registered rule.
- **The other three questions don't change:**
  - **H1:** cancer program websites still pass the basic checks slightly more often than the top 200,000 websites (46.2% against 43.4%).
  - **H2:** there is still no step-down by hospital type.
  - **H3:** the two tools still barely agree (rank correlation 0.11).

## 1. What was done
- **The list:** 91 websites that neither tool could read and whose listed address was already unreachable before the scans. They serve 106 hospitals.
  - `report/exploratory/unreadable_unreachable_websites.xlsx` lists them.
  - The owner's team confirmed each hospital's current website by hand: `report/exploratory/confirmed_addresses_20261125.xlsx`.
- **Where the hospitals went:**
  - **77 hospitals** now point to 41 websites the study had already measured, mostly their health system's main site. They take that website's results. For 1 of them, the confirmed website is the one already listed, which still did not answer.
  - **29 hospitals** point to 28 websites the study had never seen. These were measured in a new wave, `AC-2026-11-25`, with the same tools and settings as the census, on 2026-11-26 between 00:21 and 00:30 UTC.
    - Every address answered, with no redirect.
    - **Cloudflare:** 28 scans completed, 4 were blocked, 21 have scores.
    - **Lighthouse:** all 28 were measured, with no errors and no blocks.
    - The wave passes its own completeness check.
- **The 4 Cloudflare blocks** were scanned again on 2026-11-27 between 01:33 and 01:35 UTC, 25.1–25.2 hours after their first scans.
  - All 4 scans completed and all 4 blocked the scanner again, so all 4 are confirmed blocks. They serve 4 hospitals (3 small community, 1 academic).
  - 2 of them are blocks under the original coding too. The other 2 are checker refusals (amendment A3).
  - One second scan ran from a Cloudflare data center in France; the other three, and all first scans, ran from the US.
  - 183 of the 184 hospitals whose first Cloudflare scan was blocked now have a second observation. The exception is a census website whose own second scan failed during the census.
  - The wave still passes its completeness check.
- **The re-analysis:** the unchanged analysis code ran on copies with the corrected addresses (`src/aro/corrected.py`; results in `outputs/AC-2026-11-25/corrected/`). Clusters were recomputed, because many moved hospitals now share their health system's website. The tables come from `src/aro/explore.py`.

## 2. The four questions with corrected addresses
| | Listed addresses (the study) | Corrected addresses |
|---|---|---|
| H1 index (websites) | 45.9% (502); not supported | 46.2% (526); not supported |
| H2 | not supported (1,287 hospitals) | not supported (1,287 hospitals) |
| H3 rank correlation (websites) | 0.097 (450); supported | 0.105 (471); supported |
| H4 union (hospitals measured) | 19.6%, 95% CI 15.3–24.5% (1,169); supported | 16.7%, 95% CI 12.2–21.8% (1,234); supported |
| — refuse a named AI agent / through `*` / blocked twice | 21 / 6 / 202 hospitals | 22 / 10 / 174 hospitals |
| H4, original coding of checker refusals | 15.0% (11.1–19.5%); supported | 11.9% (8.1–16.5%); not supported |
| Hospitals outside H4 because their website could not be measured | 118 | 53 |

## 3. Could anything get in? (hospitals in the four tiers, corrected addresses)
| | Both tools read the homepage | Only Cloudflare | Only Lighthouse | Neither: blocked | Neither: no response | No website |
|---|---|---|---|---|---|---|
| Corrected addresses (1,287) | 1,036 (80.5%) | 14 | 191 | 15 | 19 | 12 |
| Listed addresses (1,287) | 944 (73.3%) | 14 | 179 | 54 | 84 | 12 |

"Only Lighthouse" is mostly websites that blocked Cloudflare's scanner but loaded in Chrome. By tier and region, see the workbook.

## 4. US regions (Census regions; hospitals in the four tiers; corrected addresses; descriptive only)
| Region | Hospitals | Cloudflare Content Site score, mean | Lighthouse agentic pass fraction, mean | Accessibility, mean | Refuse or block (H4 population) | Neither tool could read |
|---|---|---|---|---|---|---|
| Northeast | 234 | 42.1 | 55.7% | 93.0 | 10.7% | 5.6% |
| Midwest | 362 | 39.3 | 68.5% | 95.0 | 23.2% | 1.1% |
| South | 470 | 41.7 | 62.9% | 93.2 | 15.7% | 2.6% |
| West | 221 | 42.9 | 62.4% | 92.5 | 14.3% | 2.3% |
| All | 1,287 | 41.4 | 63.1% | 93.6 | 16.7% | 2.6% |

- **Midwest:** the highest share turning AI away (23.2%), but also the highest Lighthouse score.
- **Northeast:** the lowest share turning AI away (10.7%), but also the lowest Lighthouse score.
- These are descriptions, not tests. Shared websites cluster within health systems, so a few large systems can move a region's figures.

## 5. Other criteria (websites in use after the correction)
- **Basics:**
  - 99.0% of the 690 websites use https.
  - robots.txt could be read for 76.4%.
- **AI rules in robots.txt:**
  - 21 websites refuse only AI-training crawlers;
  - 19 refuse a named AI assistant or AI search tool;
  - 4 refuse every crawler through `*`;
  - 15 declare content signals (Cloudflare's check).
- **Newer agent features are almost absent.** Among the 550 websites whose Cloudflare scan could be read:
  - no website passes Cloudflare's checks for agent skills, an API catalog, MCP server cards, WebMCP, agent-to-agent cards or agent payments;
  - 27 (4.9%) offer OAuth discovery.
- **Lighthouse (642 measured websites):**
  - 39 have an llms.txt guide for AI;
  - none passes the ARD manifest check;
  - none has WebMCP tools.
- **Accessibility problems most often found:**
  - headings out of order (42.6% of websites tested);
  - a visible label that differs from the name assistive software reads (38.8%);
  - low color contrast (34.8%);
  - links without a name (25.4%).
- **Who hosts or protects the websites** (network of the homepage's address): Cloudflare 30.7%, Amazon 16.1%, Akamai 10.0%, Fastly 8.7%, Microsoft 8.1%, Imperva 1.4%.
- **Patient-record (EHR) vendor,** from federal data matched to hospitals: Epic 701 of 1,287 hospitals, Oracle Health 180, MEDITECH 84, HCA 53; unknown 244.

## 6. Caveats
- **Chosen after the results were seen.** Everything here is exploratory and descriptive; the pre-registered verdicts stand.
- **Checked by hand.** The study was designed to involve no human judgment. These addresses were confirmed by a person, so they carry that person's choices. Where a hospital's page sits inside a health-system website, the study measures that website's homepage, as it does for all shared websites.
- **A different week.** The 28 new websites were measured a week after the census, against the same Radar benchmark week (2026-11-16).
- **Same tool limits.** The 500-character robots.txt preview (amendment A4) still limits what file-level signals can be seen.
- **Private.** Hospital names come from the ACS list, and this addendum and its workbook stay private, like the dataset.

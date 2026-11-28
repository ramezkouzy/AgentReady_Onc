"""Freeze direct-check scope after archive recovery, before issuing requests."""
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from composite_measures import WEIGHTS, document_key, origin
from recovery_resources import VERSION, PROTOCOL_PATHS, SITEMAP_PATHS, LINK_RELS

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/composite_recovery_2026_11_28'
d=pd.read_csv(OUT/'archive_measurements.csv');p=pd.read_csv(ROOT/'expanded_audit/runs/pages_full_v2/page_metrics.csv').set_index('page_id')
frame=json.loads((ROOT/'expanded_audit/config/pages/frame.json').read_text());byid={r['page_id']:r for r in frame}
protocol={
 'version':VERSION,'frozen_utc':datetime.now(timezone.utc).isoformat(),
 'baseline_git_commit':'af4bee64a2ba4dfbe0e54e908bdc11fe42265994',
 'baseline_policy':'Preserve baseline vendor results and determinate composite cells, except documented denied-Markdown coding correction. Fill only unresolved cells.',
 'archive_policy':'Latest matching production archive attempt, including unsuccessful attempts. Match requested or established final document; root checks match actual resource origin. No success-based selection.',
 'new_wave':'Direct study-User-Agent HTTP GET and targeted passive Chromium on missing technical observations. No Lighthouse or Cloudflare scan endpoint called.',
 'concurrency':8,'per_host_gap_ms':2000,'http_timeout_ms':20000,'navigation_timeout_ms':25000,
 'render_wait_ms':4000,'max_body_bytes':10485760,'max_redirects':10,'attempts_per_job':1,
 'retry_policy':'One subsequent request allowed only for transient network timeout, 5xx or 429 with manageable Retry-After; retain every attempt. DNS/TLS failures are not absences.',
 'http_identification':'Same Chrome study UA as baseline plus AgentReadyOncologyResearch/1.1.1; never impersonate named commercial bots.',
 'missing_policy':'403/401/429/5xx, DNS/TLS/timeouts, unparseable policy, truncation, and scope mismatches remain unknown. 404/410 establishes only tested-resource absence, not target-page feature absence.',
 'robots':'Full UTF-8 text, merged repeated agent groups, archived and direct rules evaluated at exact observed path/query. Retain conservative 403/429 unknown despite RFC9309 crawler MAY-access semantics.',
 'sitemap_candidates':SITEMAP_PATHS,'sitemap_discovery':'Also test up to four explicit same-origin Sitemap directives from complete robots evidence; finite panel, not a site-wide absence claim.',
 'protocol_candidates':PROTOCOL_PATHS,'protocol_scope':'Finite legacy path panel matching retained Cloudflare checks. Emerging MCP conventions may differ. Zero requires all tested alternatives negative plus observed no WebMCP toolname. No universal no-API/MCP inference.',
 'protocol_validation':'Direct positives require parseable JSON with minimum protocol-specific structure; not full conformance or endpoint functionality. Provider-reported archival positives retain their own validation mode.',
 'protected_resource_scope':'Origin-level well-known resource, plus path-qualified metadata when target path is non-root. No authentication or token exchange.',
 'link_relations':sorted(LINK_RELS),'link_validation':'RFC8288-style header parsing; retained compatible relation set. Presence is not functional endpoint testing.',
 'markdown':'GET exact target with Accept: text/markdown; 2xx text/markdown positive; 2xx other representation or 406 negative; denial unknown.',
 'llms':'Full non-HTML text at /llms.txt; estimated tokens ceil(actual body bytes/4), ceiling32768. This remains an approximate token-cost proxy.',
 'unchanged_scoring':'15 original weights; four domains x25. Do not lower the 50-rendered-token SSR screen or impute unknowns.',
 'structural_exclusions':'Invalid/non-web addresses, non-HTML targets, baseline very-short rendered text and unresolved different-document comparisons remain explicit. No automatic URL correction.',
 'time_and_client':'Best-available mixed-wave evidence score, not a contemporaneous rescan. Export per-cell observation times, source/client flags and archive-only versus supplemented sensitivities.',
 'references':['https://www.rfc-editor.org/rfc/rfc9309.html','https://www.rfc-editor.org/rfc/rfc8288.html',
  'https://www.sitemaps.org/protocol.html','https://www.rfc-editor.org/rfc/rfc9727.html',
  'https://www.rfc-editor.org/rfc/rfc8414.html','https://www.rfc-editor.org/rfc/rfc9728.html',
  'https://developers.cloudflare.com/fundamentals/reference/markdown-for-agents/',
  'https://github.com/modelcontextprotocol/ext-server-card/blob/main/docs/discovery.md']}
pp=OUT/'targeted_protocol.json'
if pp.exists():
 old=json.loads(pp.read_text());protocol['frozen_utc']=old['frozen_utc'];assert protocol==old,'Frozen protocol changed; create a new version/run.'
else:pp.write_text(json.dumps(protocol,indent=2)+'\n')
jobs={};excluded=[]
for _,r in d.iterrows():
 row=p.loc[r.page_id];f=byid[r.page_id];missing=[k for k in WEIGHTS if pd.isna(r[k])]
 if not missing:continue
 if not f['url_eligible']:
  excluded.append({'page_id':r.page_id,'reason':'invalid_or_nonweb_listed_address','components':missing});continue
 url=f['target_url'];key=document_key(url)
 needs_http=any(k in missing for k in ['access_http','html_efficiency'])
 needs_browser=any(k in missing for k in ['healthcare_jsonld','semantic_controls','canonical','temporal'])
 ssr='ssr_ratio' in missing
 if row['page.http.state']=='non_html':
  needs_http=needs_browser=False;excluded.append({'page_id':r.page_id,'reason':'non_html_target_core_features_not_applicable','components':[k for k in missing if k in ['access_http','html_efficiency','ssr_ratio','healthcare_jsonld','semantic_controls','canonical','temporal']]})
 if ssr and row['page.http.state']=='measured' and row['page.browser.state']=='measured':
  reason='short_rendered_text_quality_screen' if pd.notna(row['page.rendered_main_tokens']) and row['page.rendered_main_tokens']<50 else 'different_baseline_documents_not_a_comparable_ratio'
  excluded.append({'page_id':r.page_id,'reason':reason,'components':['ssr_ratio']})
 elif ssr:
  needs_http|=row['page.http.state']!='measured'
  needs_browser|=row['page.browser.state']!='measured'
 need_link='link_header' in missing
 needs_http|=need_link
 if not needs_http and not needs_browser:continue
 job=jobs.setdefault(key,{'job_id':'page-'+hashlib.sha256(key.encode()).hexdigest()[:20],
     'kind':'page','url':url,'page_ids':[],'needs_http':False,'needs_browser':False,'needs_content':False,'rate_keys':[]})
 job['page_ids'].append(r.page_id);job['needs_http']|=bool(needs_http);job['needs_browser']|=bool(needs_browser)
 job['needs_content']|=any(k in missing for k in ['access_http','html_efficiency','ssr_ratio'])
 job['rate_keys']=sorted(set(job['rate_keys']+[origin(url)]+f.get('domain_site_ids',[])))
jobs=list(jobs.values())
(OUT/'page_jobs.json').write_text(json.dumps(jobs,indent=2)+'\n')
(OUT/'structural_exclusions.json').write_text(json.dumps(excluded,indent=2)+'\n')
print(json.dumps({'unique_page_jobs':len(jobs),'http_jobs':sum(x['needs_http'] for x in jobs),'browser_jobs':sum(x['needs_browser'] for x in jobs),'structural_exclusion_records':len(excluded),'protocol_sha256':hashlib.sha256(pp.read_bytes()).hexdigest()},indent=2))

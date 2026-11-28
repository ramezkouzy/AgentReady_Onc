"""Freeze newly discovered sitemap probes and one justified transient-failure retry."""
import json
import re
from pathlib import Path
import pandas as pd
from composite_measures import origin

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/composite_recovery_2026_11_28'
d=pd.read_csv(OUT/'recovered_measurements.csv').set_index('page_id')
records=[];attempted=set();responsive=set()
for directory in [OUT/'page_checks',*sorted(OUT.glob('resource_checks*'))]:
 for file in (directory/'sites').glob('*.json'):
  r=json.loads(file.read_text());records.append((file,r));attempted.add(r['job_id'])
  res=r.get('http') if r['kind']=='page' else r.get('response');res=res or {};status=res.get('status')
  if status in [200,201,204,404,410]:responsive.add(origin(r['url']))

follow=[j for j in json.loads((OUT/'resource_jobs.json').read_text()) if origin(j['url']) and j['job_id'] not in attempted]
(OUT/'resource_followup_jobs_01_frozen.json').write_text(json.dumps(follow,indent=2)+'\n')
component={'robots':['robots_present','retrieval_allowed','content_signal'],'sitemap':['sitemap'],
 'llms':['llms_within_ceiling'],'markdown':['markdown'],'mcp':['protocol'],'api_catalog':['protocol'],
 'oauth':['protocol'],'protected_resource':['protocol']}
resources=[];pages=[];ineligible=[]
for file,r in records:
 if '--retry' in r['job_id']:continue
 res=(r.get('http') if r['kind']=='page' else r.get('response')) or {}
 status=res.get('status');error=res.get('error') or ''
 transient=status in [500,502,503,504,520,521,522,523,524] or bool(re.search(r'Timeout|ETIMEDOUT|ECONNRESET',error,re.I))
 active=origin(r['url']) in responsive
 if r['kind']=='page':
  # Baseline and targeted page attempts already exist; no additional browser pass.
  continue
 else:
  needed=any(any(pd.isna(d.loc[pid,k]) for k in component[r['kind']]) for pid in r['page_ids'])
  if active and transient and needed:
   j={k:r[k] for k in ['kind','url','page_ids','rate_keys','headers']};j.update(job_id=r['job_id']+'--retry1',retry_of_job_id=r['job_id']);resources.append(j)
  elif transient and needed:ineligible.append({'job_id':r['job_id'],'reason':'no_independent_responsive_origin_observation_in_this_wave','source':str(file)})
(OUT/'resource_retry_jobs_01_frozen.json').write_text(json.dumps(resources,indent=2)+'\n')
(OUT/'page_retry_jobs_01_frozen.json').write_text(json.dumps(pages,indent=2)+'\n')
rule={'rule':'At most one retry, with unchanged client/timeout, for an unresolved transient timeout/reset or 5xx on an origin independently observed to respond 200/201/204/404/410 in the same wave. No retry of determinate cells, 401/403, TLS/certificate validation failures, persistent DNS failure, or arbitrary endpoint failure. Eligibility uses responsiveness, never positive/negative feature value.',
 'followup':'New finite-panel same-origin sitemap URLs found in complete saved/current robots evidence; no XML link crawl.',
 'resources_to_retry':len(resources),'pages_to_retry':len(pages),'page_retry_policy':'No additional page/browser attempts after baseline plus targeted collection','new_discovery_requests':len(follow),'nonresponsive_origin_deferrals':ineligible}
(OUT/'retry_selection_rule.json').write_text(json.dumps(rule,indent=2)+'\n')
print(json.dumps({k:v for k,v in rule.items() if k!='nonresponsive_origin_deferrals'},indent=2))

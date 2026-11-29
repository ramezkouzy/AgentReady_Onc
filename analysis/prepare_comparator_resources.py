"""Freeze finite resource jobs after the frozen core collection; no network calls."""
import argparse,hashlib,json
from pathlib import Path
from urllib.parse import urlsplit
from comparator_measurements import anchor
from composite_measures import origin,document_key
from recovery_resources import PROTOCOL_PATHS,SITEMAP_PATHS
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs/comparator_panels_2026_11_28'
p=argparse.ArgumentParser();p.add_argument('--discovered-sitemaps',action='store_true');a=p.parse_args()
frame=json.loads((OUT/'panel_frame.json').read_text());sites={r['page_id']:r for r in frame};jobs={}
def add(kind,url,pid,headers):
 key=kind+'\0'+document_key(url);job=jobs.setdefault(key,{'job_id':kind+'-'+hashlib.sha256(key.encode()).hexdigest()[:20],'kind':kind,'url':url,'headers':headers,'page_ids':[],'rate_keys':[]})
 if pid not in job['page_ids']:job['page_ids'].append(pid)
 job['rate_keys']=sorted(set(job['rate_keys']+sites[pid]['domain_site_ids']))
records={f.stem:json.loads(f.read_text()) for f in (OUT/'core/sites').glob('*.json')};assert len(records)==52
for pid,r in records.items():
 url=anchor(r);o=origin(url)
 if a.discovered_sitemaps:continue
 add('link',url,pid,{})
 add('markdown',url,pid,{'Accept':'text/markdown'})
 add('robots',o+'/robots.txt',pid,{'Accept':'text/plain'})
 add('llms',o+'/llms.txt',pid,{'Accept':'text/plain, text/markdown;q=0.9'})
 for path in SITEMAP_PATHS:add('sitemap',o+path,pid,{'Accept':'application/xml, text/xml;q=0.9, */*;q=0.1'})
 for kind,paths in PROTOCOL_PATHS.items():
  paths=list(paths)
  if kind=='protected_resource' and urlsplit(url).path not in ['', '/']:paths.append('/.well-known/oauth-protected-resource'+urlsplit(url).path)
  for path in paths:add(kind,o+path,pid,{'Accept':'application/linkset+json, application/json'} if kind=='api_catalog' else {'Accept':'application/json'})
if a.discovered_sitemaps:
 from comparator_measurements import endpoint_records
 index,attempts=endpoint_records(sorted(OUT.glob('resources*')));attempted={(r['kind'],document_key(r['url'])) for r in attempts}
 initial=json.loads((OUT/'resource_jobs.json').read_text())
 assert all((j['kind'],document_key(j['url'])) in attempted for j in initial),'Wait for the complete initial resource panel before freezing discovery jobs'
 for pid,r in records.items():
  o=origin(anchor(r));robot=index.get(('robots',document_key(o+'/robots.txt')))
  if not robot:continue
  if any((index.get(('sitemap',document_key(o+s))) or {}).get('value')==1 for s in SITEMAP_PATHS):continue
  for url in [x for x in robot['detail'].get('sitemaps',[]) if origin(x)==o][:4]:
   if ('sitemap',document_key(url)) not in attempted:add('sitemap',url,pid,{'Accept':'application/xml, text/xml;q=0.9, */*;q=0.1'})
name='discovered_sitemap_jobs.json' if a.discovered_sitemaps else 'resource_jobs.json';path=OUT/name;payload=json.dumps(list(jobs.values()),indent=2)+'\n'
if path.exists():assert path.read_text()==payload,'Refuse changing frozen jobs'
else:path.write_text(payload)
print(json.dumps({'jobs':len(jobs),'job_file':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},indent=2))

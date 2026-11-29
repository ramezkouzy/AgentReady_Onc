"""Shared frozen component extraction for comparator and direct-only sensitivity evidence."""
import gzip,hashlib,json,math
from pathlib import Path
from urllib.parse import urlsplit
from composite_measures import WEIGHTS,RETRIEVAL,TRAINING,origin,document_key,policy,tri_and,tri_or,score
from recovery_html import measure_site
from recovery_resources import resource_value,PROTOCOL_PATHS,SITEMAP_PATHS

CORE=['access_http','html_efficiency','ssr_ratio','healthcare_jsonld','semantic_controls','canonical','temporal']
def body(ref,directory):
 if not ref:return b''
 raw=gzip.decompress((Path(directory)/ref['path']).read_bytes());assert hashlib.sha256(raw).hexdigest()==ref['sha256'];return raw

def endpoint_records(directories):
 index={};rows=[]
 for directory in directories:
  for file in sorted((directory/'sites').glob('*.json')):
   r=json.loads(file.read_text());kind=r['kind'];res=r.get('response') or {}
   if kind=='page':kind='link';res=r.get('http') or {};ref=res.get('archive')
   else:ref=res.get('body_archive')
   if kind=='link' and r.get('kind')=='page' and not r.get('needs_http'):continue
   url=r['url'];raw=body(ref,directory)
   value,reason,detail=resource_value(kind,res.get('status'),res.get('headers') or {},raw,url,res.get('url') or url,res.get('truncated',False))
   if res.get('state')=='challenge_signature':value=None;reason='challenge_response'
   item={'value':value,'reason':reason,'detail':detail,'source':str(file),'status':res.get('status'),'final_url':res.get('url'),'url':url,'kind':kind,'observed_utc':r.get('finished_utc'),'page_ids':r.get('page_ids',[]),'error':(res.get('error') or '').split('\n')[0]}
   key=(kind,document_key(url))
   if key not in index or (item['observed_utc'] or '',str(file))>(index[key]['observed_utc'] or '',index[key]['source']):index[key]=item
   rows.append(item)
 return index,rows

def anchor(record):
 for client in ['http','browser']:
  r=record.get(client) or {}
  if r.get('status') is not None and document_key(r.get('url')):return r['url']
 return record['requested_url']

def interpret_core(record,directory):
 values,extra=measure_site(record,directory);a=anchor(record)
 result={**values,**extra,'anchor_url':a,'effective_origin':origin(a),'source':str(Path(directory)/'sites'/f"{record['page_id']}.json")}
 for client in ['http','browser']:
  c=record.get(client) or {};state=c.get('state');status=c.get('status');positive=status in [401,403,429] or state=='challenge_signature'
  result[client+'_restriction']=float(positive) if status is not None or state=='challenge_signature' else None
  result[client+'_measured_html']=float(state=='measured') if state not in [None,'invalid_url'] else None
  # Acquisition failure is an observed outcome, distinct from unknown feature absence.
  result[client+'_transport_failure']=float(status is None and state not in [None,'invalid_url']) if state not in [None,'invalid_url'] else None
  result[client+'_state']=state;result[client+'_status']=status;result[client+'_final_url']=c.get('url')
  result[client+'_error']=(c.get('error') or c.get('navigation_error') or '').split('\n')[0]
  result[client+'_restriction_state']='restricted' if positive else 'not_restricted_response' if status is not None else 'transport_unresolved'
 result['clients_same_document']=document_key((record.get('http') or {}).get('url'))==document_key((record.get('browser') or {}).get('url')) if all((record.get(c) or {}).get('status') is not None for c in ['http','browser']) else None
 return result

def components(core,index):
 values={k:core.get(k) for k in WEIGHTS};decisions={k:dict(reason='frozen_core_extraction' if core.get(k) is not None else 'unresolved_core_observation',sources=[core['source']]) for k in CORE}
 a=core['anchor_url'];o=origin(a)
 def get(kind,url):return index.get((kind,document_key(url)))
 def assign(k,value,reason,items):
  values[k]=value;decisions[k]={'reason':reason,'sources':list(dict.fromkeys(i['source'] for i in items if i)),'endpoint_decisions':[{x:i.get(x) for x in ['kind','url','final_url','status','reason','value','error']} for i in items if i]}
 for k,kind,url in [('link_header','link',a),('markdown','markdown',a),('llms_within_ceiling','llms',o+'/llms.txt')]:
  item=get(kind,url);v=item['value'] if item else None;reason=item['reason'] if item else 'not_directly_observed'
  if item and kind in ['link','markdown'] and document_key(item.get('final_url'))!=document_key(a):v=None;reason='different_final_document'
  assign(k,v,reason,[item])
 robot=get('robots',o+'/robots.txt');rules=None;sitemaps=[]
 if robot and robot['value'] is not None:
  assign('robots_present',robot['value'],robot['reason'],[robot]);rules=robot['detail'].get('rules',{}) if robot['value']==1 else {}
  assign('content_signal',float(bool(robot['detail'].get('content_signals'))) if robot['value']==1 else 0.,'robots_content_signal_presence',[robot]);sitemaps=robot['detail'].get('sitemaps',[])
  u=urlsplit(a);path=(u.path or '/')+('?' + u.query if u.query else '')
  permissions={bot:float(policy(rules,bot,path)[0]) for bot in RETRIEVAL+TRAINING}
  assign('retrieval_allowed',tri_and([permissions[b] for b in RETRIEVAL]),'exact_path_robots_policy',[robot]);decisions['retrieval_allowed']['permissions']=permissions
 else:
  for k in ['robots_present','content_signal','retrieval_allowed']:assign(k,None,robot['reason'] if robot else 'not_directly_observed',[robot])
 urls=list(dict.fromkeys([o+x for x in SITEMAP_PATHS]+[x for x in sitemaps if origin(x)==o][:4]));items=[get('sitemap',u) for u in urls]
 vals=[x['value'] if x else None for x in items];external=any(origin(x)!=o for x in sitemaps)
 if external:vals.append(None)
 assign('sitemap',tri_or(vals),'finite_sitemap_panel_union_with_unresolved_external' if external else 'finite_sitemap_panel_union',items)
 groups=[];protocol_items=[]
 for kind,paths in PROTOCOL_PATHS.items():
  paths=list(paths)
  if kind=='protected_resource' and urlsplit(a).path not in ['', '/']:paths.append('/.well-known/oauth-protected-resource'+urlsplit(a).path)
  items=[get(kind,o+x) for x in paths];protocol_items+=items;groups.append(tri_or([x['value'] if x else None for x in items]))
 assign('protocol',tri_or(groups+[core.get('webmcp_toolname')]),'finite_protocol_panel_plus_observed_WebMCP',protocol_items)
 decisions['protocol']['webmcp_toolname']=core.get('webmcp_toolname')
 decisions['protocol']['sources'].append(core['source'])
 values['functional_accessibility']=tri_and([values['access_http'],values['retrieval_allowed'],None if values['ssr_ratio'] is None else float(values['ssr_ratio']>=.5)])
 scored=score({k:values[k] for k in WEIGHTS});scored.pop('domains');values.update(scored)
 neutral={k:v for k,v in WEIGHTS.items() if k!='healthcare_jsonld'}
 values['sector_neutral_composite']=sum(values[k]*v[1] for k,v in neutral.items())*100/92 if all(values[k] is not None for k in neutral) else None
 values['cross_origin_resource_redirect']=any(i and origin(i.get('final_url'))!=origin(i['url']) for d in decisions.values() for i in d.get('endpoint_decisions',[]) if i.get('final_url'))
 return values,decisions
